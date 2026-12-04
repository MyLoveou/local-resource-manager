<template>
  <n-modal
    :show="show"
    preset="card"
    :title="t('settings' /* i18n: 设置 */)"
    style="width: 640px"
    @update:show="onShow"
  >
    <n-tabs
      type="line"
      display-directive="show"
      :value="activeTab"
      @update:value="activeTab = $event"
    >
      <n-tab-pane name="scrape" :tab="t('scrape' /* i18n: 刮削 */)">
        <p v-if="view?.scrape.tmdb.envLocked" class="set-modal__hint">
          {{ t('tmdbKeyIsProvidedByAn' /* i18n: TMDB Key 由环境变量提供 */) }}
        </p>
        <n-form-item label="TMDB API Key">
          <n-input
            v-model:value="tmdbKey"
            type="password"
            show-password-on="click"
            :disabled="busy || view?.scrape.tmdb.envLocked"
            :placeholder="tmdbPlaceholder"
          />
        </n-form-item>
        <p v-if="view?.scrape.bangumi.envLocked" class="set-modal__hint">
          {{ t('bangumiTokenIsProvidedByAn' /* i18n: Bangumi Token 由环境变量提供 */) }}
        </p>
        <n-form-item :label="t('bangumiTokenOptional' /* i18n: Bangumi Token（可选） */)">
          <n-input
            v-model:value="bangumiToken"
            type="password"
            show-password-on="click"
            :disabled="busy || view?.scrape.bangumi.envLocked"
            :placeholder="bangumiPlaceholder"
          />
        </n-form-item>
        <p v-if="view?.scrape.mikan.envLocked" class="set-modal__hint">
          {{ t('mikanAddressIsProvidedByAn' /* i18n: 蜜柑地址由环境变量提供 */) }}
        </p>
        <n-form-item :label="t('mikanBaseUrl' /* i18n: 蜜柑 Base URL */)">
          <n-input v-model:value="mikanUrl" :disabled="busy || view?.scrape.mikan.envLocked" />
        </n-form-item>
        <n-button size="small" type="primary" :loading="busy" @click="saveScrape">
          {{ t('save' /* i18n: 保存 */) }}
        </n-button>
      </n-tab-pane>
      <n-tab-pane name="system" :tab="t('system' /* i18n: 系统 */)">
        <SystemPathsPanel :view="view" @update:view="view = $event" />
      </n-tab-pane>
      <n-tab-pane name="consume" :tab="t('playbackChannel' /* i18n: 消费渠道 */)">
        <p class="set-modal__hint">
          {{
            t(
              'theCustomCommandIsSplitOn' /* i18n: 自定义命令按空格拆成参数，{path} 单独成一段，不要加引号。例如：mpv {path} */,
            )
          }}
        </p>
        <div v-for="row in channelRows" :key="row.type" class="set-modal__channel">
          <div class="set-modal__label">
            {{ row.label }}
          </div>
          <n-select
            size="small"
            :value="channels[row.type]?.mode"
            :options="row.modes"
            :disabled="busy"
            @update:value="(value: ChannelMode) => setMode(row.type, value)"
          />
          <n-input
            v-if="channels[row.type]?.mode === 'command'"
            size="small"
            :value="channels[row.type]?.command ?? ''"
            :placeholder="t('programPath' /* i18n: 程序 {path} */)"
            :disabled="busy"
            @update:value="(value: string) => setCommand(row.type, value)"
          />
        </div>
        <n-button size="small" type="primary" :loading="busy" @click="saveConsume">
          {{ t('save' /* i18n: 保存 */) }}
        </n-button>
      </n-tab-pane>
      <n-tab-pane name="watch" :tab="t('watchedFolders' /* i18n: 监视目录 */)">
        <p v-if="watchEnvLocked" class="set-modal__hint">
          {{ t('watchedFoldersAreProvidedByAn' /* i18n: 监视目录由环境变量提供，不能在此修改 */) }}
        </p>
        <p v-else class="set-modal__hint">
          {{
            t(
              'sourceFoldersAreWatchedPerResource' /* i18n: 按资源类型监视源目录，目录内新增文件会自动进入对应类型。保存后立即生效。 */,
            )
          }}
        </p>
        <div v-for="row in watchRows" :key="row.type" class="set-modal__watch">
          <div class="set-modal__watch-head">
            <div class="set-modal__label">
              {{ row.label }}
            </div>
            <n-button size="tiny" :disabled="busy || watchEnvLocked" @click="addWatchDir(row.type)">
              {{ t('addFolder' /* i18n: 添加目录 */) }}
            </n-button>
          </div>
          <div class="set-modal__watch-tags">
            <n-tag
              v-for="dir in watchDirs[row.type] ?? []"
              :key="dir"
              closable
              size="small"
              :disabled="busy || watchEnvLocked"
              @close="removeWatchDir(row.type, dir)"
            >
              {{ dir }}
            </n-tag>
            <span v-if="!watchDirs[row.type]?.length" class="set-modal__watch-empty">{{
              t('notWatched' /* i18n: 未监视 */)
            }}</span>
          </div>
        </div>
        <n-button
          size="small"
          type="primary"
          :loading="busy"
          :disabled="watchEnvLocked"
          @click="saveWatch"
        >
          {{ t('save' /* i18n: 保存 */) }}
        </n-button>
      </n-tab-pane>
      <n-tab-pane name="parse" :tab="t('nameParsing' /* i18n: 命名解析 */)">
        <p class="set-modal__hint">
          {{
            t(
              'oneRegexPerLineWithNamed' /* i18n: 每行一条正则，命名组：title / author / bv / ep / date。用户规则优先于内置 bilidown 规则；不匹配时按文件名原样导入。文件名带 BV 的视频会自动获取元数据。 */,
            )
          }}
        </p>
        <n-input
          type="textarea"
          :autosize="{ minRows: 4, maxRows: 12 }"
          :value="parseRulesText"
          placeholder="^(?P<ep>\d+)-UP (?P<author>.+?)-(?P<bv>BV1[0-9A-Za-z]{9})-(?P<date>\d{4}-\d{1,2}-\d{1,2})-(?P<title>.+)$"
          :disabled="busy"
          @update:value="parseRulesText = $event"
        />
        <div class="set-modal__parse-switches">
          <n-switch
            :value="parseTitleWithEp"
            :disabled="busy"
            @update:value="parseTitleWithEp = $event"
          />
          <span>{{ t('titlesHaveAnEpPrefix43' /* i18n: 标题带 EP 前缀（43. 标题） */) }}</span>
        </div>
        <div class="set-modal__parse-switches">
          <n-switch
            :value="parseAutoCollection"
            :disabled="busy"
            @update:value="parseAutoCollection = $event"
          />
          <span>{{
            t(
              'groupWatchedVideosIntoCollectionsAutomatically' /* i18n: 监视视频自动归集合集（按目录名） */,
            )
          }}</span>
        </div>
        <n-button size="small" type="primary" :loading="busy" @click="saveParse">
          {{ t('save' /* i18n: 保存 */) }}
        </n-button>
      </n-tab-pane>
      <n-tab-pane name="update" :tab="t('update' /* i18n: 更新 */)">
        <p class="set-modal__hint">
          {{ t('currentVersion' /* i18n: 当前版本： */) }}{{ update.status.currentVersion || '—' }}
        </p>
        <p class="set-modal__hint">{{ t('status' /* i18n: 状态： */) }}{{ updatePhaseLabel }}</p>
        <TaskProgress
          v-if="update.status.phase === 'downloading'"
          :percentage="update.status.percent"
          processing
          :height="6"
        />
        <p v-if="update.status.phase === 'downloading'" class="set-modal__progress">
          {{ updateProgressDetail }}
        </p>
        <pre v-if="update.status.releaseNotes" class="set-modal__notes">{{
          update.status.releaseNotes
        }}</pre>
        <div class="set-modal__parse-switches">
          <n-button size="small" :loading="update.status.phase === 'checking'" @click="checkUpdate">
            {{ t('checkForUpdates' /* i18n: 检查更新 */) }}
          </n-button>
          <n-button
            v-if="update.status.phase === 'available'"
            size="small"
            type="primary"
            @click="update.download()"
          >
            {{ t('downloadUpdate' /* i18n: 下载更新 */) }}
          </n-button>
          <n-button
            v-if="update.status.phase === 'downloaded'"
            size="small"
            type="primary"
            @click="update.install()"
          >
            {{ t('restartAndInstall' /* i18n: 重启安装 */) }}
          </n-button>
          <n-button v-if="showManualDownload" size="small" quaternary @click="openReleasePage">
            {{ t('downloadManually' /* i18n: 手动下载 */) }}
          </n-button>
        </div>
        <p class="set-modal__hint set-modal__speed-tip">
          {{
            t(
              'automaticDownloadsGoThroughGithubAnd' /* i18n: 自动下载走 GitHub，速度受网络影响；较慢时可手动下载安装包。 */,
            )
          }}
        </p>
      </n-tab-pane>
    </n-tabs>
  </n-modal>
</template>

<script setup lang="ts">
import TaskProgress from '@/components/TaskProgress.vue'
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, ref, watch } from 'vue'
import {
  NButton,
  NFormItem,
  NInput,
  NModal,
  NSelect,
  NSwitch,
  NTabPane,
  NTabs,
  NTag,
} from 'naive-ui'
import { notify } from '@/application/notify'
import {
  getSettings,
  patchConsumeSettings,
  patchParseSettings,
  patchScrapeSettings,
  patchWatchSettings,
  type ChannelMode,
  type ChannelSetting,
  type SettingsView,
} from '@/infrastructure/http/settings'
import { TYPE_PROFILES } from '@/domain'
import { formatBytes, formatDuration } from '@/domain/format'
import { useUpdateStore } from '@/application/stores/update'
import SystemPathsPanel from './SystemPathsPanel.vue'
const props = defineProps<{
  show: boolean
  tab?: string
}>()
const update = useUpdateStore()
const updatePhaseLabel = computed(() => {
  const status = update.status
  switch (status.phase) {
    case 'idle':
      return t('notChecked' /* i18n: 未检查 */)
    case 'checking':
      return t('checking' /* i18n: 检查中… */)
    case 'available':
      return t('newVersionName1Available' /* i18n: 发现新版本 {name1} */, {
        name1: status.version ?? '',
      })
    case 'downloading':
      return status.percent == null
        ? t('downloading' /* i18n: 正在下载 */)
        : t('downloadingName1' /* i18n: 下载中 {name1}% */, { name1: status.percent })
    case 'downloaded':
      return t('downloadedWaitingRestartToInstall' /* i18n: 已下载，待重启安装 */)
    case 'up-to-date':
      return t('alreadyUpToDate' /* i18n: 已是最新版本 */)
    case 'error':
      return status.message || t('updateFailed' /* i18n: 更新失败 */)
    case 'unsupported':
      return status.message || t('autoUpdateIsSupportedOnlyIn' /* i18n: 仅安装版支持自动更新 */)
    default:
      return status.phase
  }
})
const RELEASE_PAGE = 'https://github.com/MyLoveou/local-resource-manager/releases/latest'
const updateProgressDetail = computed(() => {
  const { transferred, total, bytesPerSecond } = update.status
  if (!transferred) return t('connecting' /* i18n: 连接中… */)
  const parts = [`${formatBytes(transferred)}${total ? ` / ${formatBytes(total)}` : ''}`]
  if (bytesPerSecond && bytesPerSecond > 0) {
    parts.push(`${formatBytes(bytesPerSecond)}/s`)
    if (total && total > transferred) {
      parts.push(
        t('aboutName1Left' /* i18n: 剩余约 {name1} */, {
          name1: formatDuration((total - transferred) / bytesPerSecond),
        }),
      )
    }
  }
  return parts.join(' · ')
})
const showManualDownload = computed(() =>
  ['available', 'downloading', 'error', 'unsupported'].includes(update.status.phase),
)
async function checkUpdate(): Promise<void> {
  try {
    await update.check()
    if (update.status.phase === 'unsupported') {
      notify.toast.warning(
        update.status.message ||
          t('thisVersionDoesNotSupportAutomatic' /* i18n: 当前版本不支持自动更新，请手动下载 */),
      )
    }
  } catch (error) {
    notify.fromError(error, {
      context: t('checkForUpdates' /* i18n: 检查更新 */),
    })
  }
}
async function openReleasePage(): Promise<void> {
  const api = window.electron
  if (!api?.openExternal) {
    notify.toast.error(t('openingABrowserIsNotSupported' /* i18n: 当前环境不支持打开浏览器 */))
    return
  }
  const result = await api.openExternal(RELEASE_PAGE)
  if (!result.ok) notify.toast.error(result.message)
}
void update.init()
const emit = defineEmits<{
  'update:show': [boolean]
}>()
const activeTab = ref('scrape')
const busy = ref(false)
const view = ref<SettingsView | null>(null)
const tmdbKey = ref('')
const bangumiToken = ref('')
const mikanUrl = ref('')
const channels = ref<Record<string, ChannelSetting>>({})
const watchDirs = ref<Record<string, string[]>>({})
const parseRulesText = ref('')
const parseTitleWithEp = ref(false)
const parseAutoCollection = ref(false)
const MODE_LABEL: Record<ChannelMode, string> = {
  embedded: t('inlinePreview' /* i18n: 内嵌预览 */),
  system: t('systemDefault' /* i18n: 系统默认 */),
  command: t('customCommand' /* i18n: 自定义命令 */),
  workbench: t('workbench' /* i18n: 工作台 */),
}
const tmdbPlaceholder = computed(() =>
  view.value?.scrape.tmdb.configured
    ? t('configuredName1' /* i18n: 已配置 {name1} */, {
        name1: view.value.scrape.tmdb.hint ?? '',
      }).trim()
    : t('notConfigured' /* i18n: 未配置 */),
)
const bangumiPlaceholder = computed(() =>
  view.value?.scrape.bangumi.configured
    ? t('configuredName1' /* i18n: 已配置 {name1} */, {
        name1: view.value.scrape.bangumi.hint ?? '',
      }).trim()
    : t('optional' /* i18n: 可选 */),
)
const channelRows = computed(() =>
  TYPE_PROFILES.map((profile) => {
    const modes: ChannelMode[] =
      profile.type === 'work_directory'
        ? ['workbench', 'system', 'command']
        : ['embedded', 'system', 'command']
    return {
      type: profile.type,
      label: profile.label,
      modes: modes.map((value) => ({
        value,
        label: MODE_LABEL[value],
      })),
    }
  }),
)

// 可监视类型 = 有扩展名映射且非 package 型（与后端 File_Extension_Map/WATCHABLE_TYPES 对齐）
const watchRows = computed(() =>
  TYPE_PROFILES.filter(
    (profile) => profile.extensions.length > 0 && profile.ingestKind !== 'package',
  ).map((profile) => ({
    type: profile.type,
    label: profile.label,
  })),
)
const watchEnvLocked = computed(() => view.value?.watch.envLocked ?? false)
function onShow(value: boolean): void {
  emit('update:show', value)
}
async function load(): Promise<void> {
  try {
    view.value = await getSettings()
    tmdbKey.value = ''
    bangumiToken.value = ''
    mikanUrl.value = view.value.scrape.mikan.baseUrl
    channels.value = {
      ...(view.value.consume?.channels ?? {}),
    }
    watchDirs.value = {
      ...(view.value.watch?.dirs ?? {}),
    }
    parseRulesText.value = (view.value.parse?.rules ?? []).join('\n')
    parseTitleWithEp.value = view.value.parse?.titleWithEp ?? false
    parseAutoCollection.value = view.value.parse?.autoCollection ?? false
  } catch (error) {
    notify.fromError(error, {
      context: t('readSettings' /* i18n: 读取设置 */),
    })
  }
}
async function saveScrape(): Promise<void> {
  const body: {
    tmdbApiKey?: string
    bangumiAccessToken?: string
    mikanBaseUrl?: string
  } = {}
  if (!view.value?.scrape.tmdb.envLocked && tmdbKey.value.trim()) {
    body.tmdbApiKey = tmdbKey.value.trim()
  }
  if (!view.value?.scrape.bangumi.envLocked && bangumiToken.value.trim()) {
    body.bangumiAccessToken = bangumiToken.value.trim()
  }
  if (!view.value?.scrape.mikan.envLocked) {
    body.mikanBaseUrl = mikanUrl.value.trim()
  }
  if (!Object.keys(body).length) {
    notify.toast.info(t('noChangesToSave' /* i18n: 没有要保存的更改 */))
    return
  }
  busy.value = true
  try {
    view.value = await patchScrapeSettings(body)
    tmdbKey.value = ''
    bangumiToken.value = ''
    mikanUrl.value = view.value.scrape.mikan.baseUrl
    notify.toast.success(t('saved' /* i18n: 已保存 */))
  } catch (error) {
    notify.fromError(error, {
      context: t('saveScrapingSettings' /* i18n: 保存刮削设置 */),
    })
  } finally {
    busy.value = false
  }
}
function setMode(type: string, mode: ChannelMode): void {
  const current = channels.value[type] ?? {
    mode,
    command: '',
  }
  channels.value = {
    ...channels.value,
    [type]: {
      ...current,
      mode,
    },
  }
}
function setCommand(type: string, command: string): void {
  const current = channels.value[type] ?? {
    mode: 'command',
    command,
  }
  channels.value = {
    ...channels.value,
    [type]: {
      ...current,
      command,
    },
  }
}
async function saveConsume(): Promise<void> {
  busy.value = true
  try {
    view.value = await patchConsumeSettings({
      channels: channels.value,
    })
    channels.value = {
      ...(view.value.consume?.channels ?? {}),
    }
    notify.toast.success(t('saved' /* i18n: 已保存 */))
  } catch (error) {
    notify.fromError(error, {
      context: t('savePlaybackChannel' /* i18n: 保存消费渠道 */),
    })
  } finally {
    busy.value = false
  }
}
async function addWatchDir(type: string): Promise<void> {
  const api = window.electron
  if (!api?.selectDirectory) {
    notify.toast.error(t('folderSelectionIsNotAvailableIn' /* i18n: 当前环境不能选择文件夹 */))
    return
  }
  const result = await api.selectDirectory()
  // 用户取消选择不提示
  if (!result) return
  const current = watchDirs.value[type] ?? []
  if (current.includes(result)) {
    notify.toast.info(t('thisFolderIsAlreadyInThe' /* i18n: 该目录已在监视列表中 */))
    return
  }
  watchDirs.value = {
    ...watchDirs.value,
    [type]: [...current, result],
  }
}
function removeWatchDir(type: string, dir: string): void {
  const current = watchDirs.value[type] ?? []
  watchDirs.value = {
    ...watchDirs.value,
    [type]: current.filter((item) => item !== dir),
  }
}
async function saveWatch(): Promise<void> {
  busy.value = true
  try {
    view.value = await patchWatchSettings({
      dirs: watchDirs.value,
    })
    watchDirs.value = {
      ...(view.value.watch?.dirs ?? {}),
    }
    notify.toast.success(t('savedWatchingIsNowActive' /* i18n: 已保存，监视已生效 */))
  } catch (error) {
    notify.fromError(error, {
      context: t('saveWatchedFolder' /* i18n: 保存监视目录 */),
    })
  } finally {
    busy.value = false
  }
}
async function saveParse(): Promise<void> {
  const rules = parseRulesText.value
    .split('\n')
    .map((line) => line.trim())
    .filter((line) => line.length > 0)
  busy.value = true
  try {
    view.value = await patchParseSettings({
      rules,
      titleWithEp: parseTitleWithEp.value,
      autoCollection: parseAutoCollection.value,
    })
    parseRulesText.value = (view.value.parse?.rules ?? []).join('\n')
    notify.toast.success(t('saved' /* i18n: 已保存 */))
  } catch (error) {
    notify.fromError(error, {
      context: t('saveNamingRules' /* i18n: 保存命名解析规则 */),
    })
  } finally {
    busy.value = false
  }
}
watch(
  [() => props.show, () => props.tab],
  ([open, tab]) => {
    if (open && tab) activeTab.value = tab
    if (open) void load()
  },
  {
    immediate: true,
  },
)
</script>

<style scoped lang="less">
.set-modal__hint {
  font-size: 12px;
  color: var(--sm-color-text-muted);
  margin: 0 0 8px;
}

.set-modal__notes {
  max-height: 220px;
  overflow: auto;
  margin: 8px 0;
  padding: 8px;
  white-space: pre-wrap;
  font-family: inherit;
  font-size: 12px;
  color: var(--sm-color-text-muted);
  background: var(--sm-color-bg-surface);
  border-radius: var(--sm-radius-control);
}

.set-modal__progress {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--sm-color-text-muted);
}

.set-modal__speed-tip {
  margin-top: 8px;
  margin-bottom: 0;
}

.set-modal__about {
  font-size: 13px;
  margin: 0 0 var(--sm-space-3);
}

.set-modal__path {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: var(--sm-space-3);
  padding-bottom: var(--sm-space-3);
  border-bottom: 1px solid var(--sm-color-border, rgba(0, 0, 0, 0.08));
}

.set-modal__path-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.set-modal__path-buttons {
  display: flex;
  flex-shrink: 0;
  gap: 6px;
}

.set-modal__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.set-modal__backup-target {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
  color: var(--sm-color-text-muted);
  font-size: 12px;
  word-break: break-all;
}

.set-modal__label {
  font-size: 12px;
  color: var(--sm-color-text-muted);
}

.set-modal__value {
  font-size: 12px;
  line-height: 1.45;
  word-break: break-all;
}

.set-modal__channel {
  display: grid;
  grid-template-columns: 72px 140px minmax(0, 1fr);
  gap: 8px;
  align-items: center;
  margin-bottom: 10px;
}

.set-modal__watch {
  margin-bottom: 14px;
}

.set-modal__watch-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.set-modal__watch-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}

.set-modal__watch-empty {
  font-size: 12px;
  color: var(--sm-color-text-muted);
}

.set-modal__parse-switches {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 10px 0;
  font-size: 13px;
}
</style>
