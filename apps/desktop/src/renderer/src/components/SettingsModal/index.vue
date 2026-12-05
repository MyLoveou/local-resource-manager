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
        <ScrapeSettingsPanel :view="view" :busy="busy" @update:view="view = $event" />
      </n-tab-pane>
      <n-tab-pane name="assistant" :tab="t('aiAssistant' /* i18n: AI 助手 */)">
        <AssistantSettingsPanel />
      </n-tab-pane>
      <n-tab-pane name="interface" :tab="t('interface' /* i18n: 界面 */)">
        <InterfaceSettingsPanel />
      </n-tab-pane>
      <n-tab-pane name="system" :tab="t('system' /* i18n: 系统 */)">
        <SystemPathsPanel :view="view" @update:view="view = $event" />
      </n-tab-pane>
      <n-tab-pane name="consume" :tab="t('playbackChannel' /* i18n: 消费渠道 */)">
        <ConsumeSettingsPanel :view="view" :busy="busy" @update:view="view = $event" />
      </n-tab-pane>
      <n-tab-pane name="watch" :tab="t('watchedFolders' /* i18n: 监视目录 */)">
        <WatchSettingsPanel :view="view" :busy="busy" @update:view="view = $event" />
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
import { NButton, NInput, NModal, NSwitch, NTabPane, NTabs } from 'naive-ui'
import { notify } from '@/application/notify'
import { getSettings, patchParseSettings, type SettingsView } from '@/infrastructure/http/settings'
import { formatBytes, formatDuration } from '@/domain/format'
import { useUpdateStore } from '@/application/stores/update'
import SystemPathsPanel from './SystemPathsPanel.vue'
import AssistantSettingsPanel from './AssistantSettingsPanel.vue'
import ScrapeSettingsPanel from './ScrapeSettingsPanel.vue'
import ConsumeSettingsPanel from './ConsumeSettingsPanel.vue'
import WatchSettingsPanel from './WatchSettingsPanel.vue'
import InterfaceSettingsPanel from './InterfaceSettingsPanel.vue'

const props = defineProps<{
  show: boolean
  tab?: string
}>()
const emit = defineEmits<{
  'update:show': [boolean]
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
const activeTab = ref('scrape')
const busy = ref(false)
const view = ref<SettingsView | null>(null)
const parseRulesText = ref('')
const parseTitleWithEp = ref(false)
const parseAutoCollection = ref(false)
function onShow(value: boolean): void {
  emit('update:show', value)
}
async function load(): Promise<void> {
  try {
    view.value = await getSettings()
    parseRulesText.value = (view.value.parse?.rules ?? []).join('\n')
    parseTitleWithEp.value = view.value.parse?.titleWithEp ?? false
    parseAutoCollection.value = view.value.parse?.autoCollection ?? false
  } catch (error) {
    notify.fromError(error, {
      context: t('readSettings' /* i18n: 读取设置 */),
    })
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

.set-modal__section {
  margin-bottom: 16px;
}

.set-modal__provider {
  display: flex;
  flex-direction: row-reverse;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid var(--sm-color-border);
}

.set-modal__provider:last-of-type {
  border-bottom: none;
  padding-bottom: 0;
}

.set-modal__provider-name {
  font-size: 13px;
  color: var(--sm-color-text);
  line-height: 20px;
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
