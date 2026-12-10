<template>
  <n-modal
    :show="show"
    preset="card"
    :title="t('settings' /* i18n: 设置 */)"
    style="width: min(900px, 94vw)"
    :content-style="{ padding: '0' }"
    :header-style="{ fontSize: 'var(--sm-font-md)' }"
    class="set-modal"
    @update:show="onShow"
  >
    <div class="set">
      <aside class="set__nav" :aria-label="t('settings' /* i18n: 设置 */)">
        <n-input
          v-model:value="filter"
          size="small"
          clearable
          class="set__search"
          :placeholder="t('settingsSearch' /* i18n: 搜索设置 */)"
        />
        <div v-for="group in visibleGroups" :key="group.id" class="set__nav-group">
          <div class="set__nav-label">{{ group.label }}</div>
          <button
            v-for="item in group.items"
            :key="item.id"
            type="button"
            class="set__nav-item"
            :class="{ 'is-active': activeTab === item.id }"
            :title="item.desc"
            @click="selectTab(item.id)"
          >
            <span class="set__nav-name">{{ item.label }}</span>
            <span class="set__nav-desc">{{ item.desc }}</span>
            <span v-if="item.badge" class="set__badge">{{ item.badge }}</span>
          </button>
        </div>
        <p v-if="!visibleGroups.length" class="set__empty">
          {{ t('settingsNoMatch' /* i18n: 没有匹配的设置项 */) }}
        </p>
      </aside>

      <main class="set__main">
        <header class="set__head">
          <h3 class="set__title">{{ activeSection?.label }}</h3>
          <p class="set__desc">{{ activeSection?.desc }}</p>
        </header>
        <div class="set__body">
          <section v-show="activeTab === 'scrape'" class="set-pane">
            <ScrapeSettingsPanel :view="view" :busy="busy" @update:view="view = $event" />
          </section>
          <section v-show="activeTab === 'assistant'" class="set-pane">
            <AssistantSettingsPanel />
          </section>
          <section v-show="activeTab === 'interface'" class="set-pane">
            <InterfaceSettingsPanel />
          </section>
          <section v-show="activeTab === 'network'" class="set-pane">
            <NetworkSettingsPanel :view="view" :busy="busy" @update:view="view = $event" />
          </section>
          <section v-show="activeTab === 'system'" class="set-pane">
            <SystemPathsPanel :view="view" @update:view="view = $event" />
          </section>
          <section v-show="activeTab === 'consume'" class="set-pane">
            <ConsumeSettingsPanel :view="view" :busy="busy" @update:view="view = $event" />
          </section>
          <section v-show="activeTab === 'watch'" class="set-pane">
            <WatchSettingsPanel :view="view" :busy="busy" @update:view="view = $event" />
          </section>
          <section v-show="activeTab === 'parse'" class="set-pane">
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
          </section>
          <section v-show="activeTab === 'update'" class="set-pane">
            <p class="set-modal__hint">
              {{ t('currentVersion' /* i18n: 当前版本： */)
              }}{{ update.status.currentVersion || '—' }}
            </p>
            <p class="set-modal__hint">
              {{ t('status' /* i18n: 状态： */) }}{{ updatePhaseLabel }}
            </p>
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
              <n-button
                size="small"
                :loading="update.status.phase === 'checking'"
                @click="checkUpdate"
              >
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
          </section>
        </div>
      </main>
    </div>
  </n-modal>
</template>

<script setup lang="ts">
import TaskProgress from '@/components/TaskProgress.vue'
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, ref, watch } from 'vue'
import { NButton, NInput, NModal, NSwitch } from 'naive-ui'
import { notify } from '@/application/notify'
import { getSettings, patchParseSettings, type SettingsView } from '@/infrastructure/http/settings'
import { formatBytes, formatDuration } from '@/domain/format'
import { useUpdateStore } from '@/application/stores/update'
import SystemPathsPanel from './SystemPathsPanel.vue'
import AssistantSettingsPanel from './AssistantSettingsPanel.vue'
import ScrapeSettingsPanel from './ScrapeSettingsPanel.vue'
import ConsumeSettingsPanel from './ConsumeSettingsPanel.vue'
import WatchSettingsPanel from './WatchSettingsPanel.vue'
import NetworkSettingsPanel from './NetworkSettingsPanel.vue'
import InterfaceSettingsPanel from './InterfaceSettingsPanel.vue'

type Tab =
  | 'scrape'
  | 'assistant'
  | 'interface'
  | 'system'
  | 'consume'
  | 'watch'
  | 'parse'
  | 'network'
  | 'update'
type GroupId = 'library' | 'playback' | 'assistant' | 'app'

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

const activeTab = ref<Tab>(restoreTab())
const filter = ref('')
const busy = ref(false)
const view = ref<SettingsView | null>(null)
const parseRulesText = ref('')
const parseTitleWithEp = ref(false)
const parseAutoCollection = ref(false)

interface Section {
  id: Tab
  label: string
  desc: string
  keywords: string
  badge?: string
}
const sections = computed<Section[]>(() => [
  {
    id: 'scrape',
    label: t('scrape' /* i18n: 刮削 */),
    desc: t('settingsScrapeDesc' /* i18n: 刮削源、自动匹配与字段映射 */),
    keywords: 'scrape metadata source match provider 刮削 元数据 匹配 来源',
  },
  {
    id: 'watch',
    label: t('watchedFolders' /* i18n: 监视目录 */),
    desc: t('settingsWatchDesc' /* i18n: 监视目录与自动入库规则 */),
    keywords: 'watch folder auto import 监视 目录 自动 入库',
  },
  {
    id: 'parse',
    label: t('nameParsing' /* i18n: 命名解析 */),
    desc: t('settingsParseDesc' /* i18n: 文件名解析正则与归类 */),
    keywords: 'parse regex filename pattern 解析 正则 文件名 命名',
  },
  {
    id: 'consume',
    label: t('playbackChannel' /* i18n: 消费渠道 */),
    desc: t('settingsConsumeDesc' /* i18n: 各类型资源的默认打开方式 */),
    keywords: 'open player external command 播放 打开 渠道 默认',
  },
  {
    id: 'assistant',
    label: t('aiAssistant' /* i18n: AI 助手 */),
    desc: t('settingsAssistantDesc' /* i18n: AI 助手连接与模型 */),
    keywords: 'ai assistant model ollama openai api 助手 模型 地址',
  },
  {
    id: 'interface',
    label: t('interface' /* i18n: 界面 */),
    desc: t('settingsInterfaceDesc' /* i18n: 资源类型与隐私入口可见性 */),
    keywords: 'interface visibility privacy vault 界面 可见 隐私',
  },
  {
    id: 'system',
    label: t('system' /* i18n: 系统 */),
    desc: t('settingsSystemDesc' /* i18n: 数据目录、备份与恢复 */),
    keywords: 'system path backup restore data directory 系统 路径 备份 恢复 数据库',
  },
  {
    id: 'network',
    label: t('network' /* i18n: 网络 */),
    desc: t('settingsNetworkDesc' /* i18n: 代理与刮削网络 */),
    keywords: 'network proxy http socks 网络 代理 直连 例外',
  },
  {
    id: 'update',
    label: t('update' /* i18n: 更新 */),
    desc: t('settingsUpdateDesc' /* i18n: 版本检查与安装 */),
    keywords: 'update version release 更新 版本 升级',
  },
])
const groups = computed<{ id: GroupId; label: string; items: Section[] }[]>(() => [
  {
    id: 'library',
    label: t('settingsGroupLibrary' /* i18n: 资源与整理 */),
    items: sections.value.filter((item) => ['scrape', 'watch', 'parse'].includes(item.id)),
  },
  {
    id: 'playback',
    label: t('settingsGroupPlayback' /* i18n: 播放与阅读 */),
    items: sections.value.filter((item) => item.id === 'consume'),
  },
  {
    id: 'assistant',
    label: t('settingsGroupAssistant' /* i18n: 智能助手 */),
    items: sections.value.filter((item) => item.id === 'assistant'),
  },
  {
    id: 'app',
    label: t('settingsGroupApp' /* i18n: 应用与系统 */),
    items: sections.value.filter((item) =>
      ['interface', 'system', 'network', 'update'].includes(item.id),
    ),
  },
])
const visibleGroups = computed(() => {
  const keyword = filter.value.trim().toLowerCase()
  if (!keyword) return groups.value
  return groups.value
    .map((group) => ({
      ...group,
      items: group.items.filter((item) =>
        `${item.label} ${item.desc} ${item.keywords}`.toLowerCase().includes(keyword),
      ),
    }))
    .filter((group) => group.items.length > 0)
})
const activeSection = computed(() => sections.value.find((item) => item.id === activeTab.value))

function restoreTab(): Tab {
  const stored = localStorage.getItem('settings:tab')
  return isTab(stored) ? stored : 'scrape'
}
function isTab(value: string | null | undefined): value is Tab {
  return (
    value === 'scrape' ||
    value === 'assistant' ||
    value === 'system' ||
    value === 'consume' ||
    value === 'watch' ||
    value === 'parse' ||
    value === 'network' ||
    value === 'update'
  )
}
function selectTab(tab: Tab): void {
  activeTab.value = tab
  localStorage.setItem('settings:tab', tab)
}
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
    if (open && isTab(tab)) selectTab(tab)
    if (open) {
      filter.value = ''
      void load()
    }
  },
  {
    immediate: true,
  },
)
watch(visibleGroups, (list) => {
  if (!filter.value.trim() || !list.length) return
  if (!list.some((group) => group.items.some((item) => item.id === activeTab.value))) {
    selectTab(list[0].items[0].id)
  }
})
</script>

<style scoped lang="less">
.set {
  display: flex;
  height: min(66vh, 600px);
  min-height: 420px;
  border-top: 1px solid var(--sm-color-border);
}
.set__nav {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
  flex: 0 0 218px;
  width: 218px;
  padding: var(--sm-space-3);
  overflow-y: auto;
  border-right: 1px solid var(--sm-color-border);
  background: var(--sm-color-bg-muted);
  box-sizing: border-box;
}
.set__search {
  margin-bottom: var(--sm-space-2);
}
.set__nav-label {
  padding: var(--sm-space-2) var(--sm-space-2) var(--sm-space-1);
  font-size: var(--sm-font-xs);
  letter-spacing: 0.04em;
  color: var(--sm-color-text-muted);
}
.set__nav-item {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 1px;
  width: 100%;
  border: none;
  border-radius: var(--sm-radius-control);
  background: transparent;
  color: var(--sm-color-text);
  text-align: left;
  padding: 6px var(--sm-space-2);
  cursor: pointer;
}
.set__nav-item:hover {
  background: var(--sm-color-bg-surface);
}
.set__nav-item.is-active {
  background: var(--sm-color-bg-surface);
  box-shadow: inset 2px 0 0 var(--sm-color-primary);
}
.set__nav-name {
  font-size: var(--sm-font-base);
}
.set__nav-item.is-active .set__nav-name {
  color: var(--sm-color-primary);
  font-weight: 600;
}
.set__nav-desc {
  font-size: var(--sm-font-xs);
  line-height: var(--sm-line-tight);
  color: var(--sm-color-text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.set__badge {
  position: absolute;
  right: var(--sm-space-2);
  top: var(--sm-space-2);
  border-radius: 999px;
  padding: 0 5px;
  font-size: var(--sm-font-xs);
  color: var(--sm-color-on-media);
  background: var(--sm-color-primary);
}
.set__empty {
  margin: 0;
  padding: var(--sm-space-3) var(--sm-space-2);
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}
.set__main {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
  min-height: 0;
  background: var(--sm-color-bg-surface);
}
.set__head {
  flex: none;
  padding: var(--sm-space-3) var(--sm-space-4);
  border-bottom: 1px solid var(--sm-color-border);
}
.set__title {
  margin: 0;
  font-size: var(--sm-font-md);
}
.set__desc {
  margin: var(--sm-space-1) 0 0;
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}
.set__body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: var(--sm-space-4);
}
.set-pane {
  outline: none;
}
.set-modal__hint {
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
  margin: 0 0 var(--sm-space-2);
}
.set-modal__section {
  margin-bottom: var(--sm-space-4);
}
.set-modal__provider {
  display: flex;
  flex-direction: row-reverse;
  align-items: center;
  justify-content: space-between;
  gap: var(--sm-space-3);
  padding: 10px 0;
  border-bottom: 1px solid var(--sm-color-border);
}
.set-modal__provider:last-of-type {
  border-bottom: none;
  padding-bottom: 0;
}
.set-modal__provider-name {
  font-size: var(--sm-font-base);
  color: var(--sm-color-text);
  line-height: var(--sm-line-base);
}
.set-modal__provider-state {
  margin-left: var(--sm-space-2);
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}
.set-modal__provider-state[data-state='ready'] {
  color: var(--sm-color-success);
}
.set-modal__provider-state[data-state='needs_config'] {
  color: var(--sm-color-warning);
}
.set-modal__notes {
  max-height: 220px;
  overflow: auto;
  margin: var(--sm-space-2) 0;
  padding: var(--sm-space-2);
  white-space: pre-wrap;
  font-family: inherit;
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
  background: var(--sm-color-bg-surface);
  border-radius: var(--sm-radius-control);
}
.set-modal__progress {
  margin: 6px 0 0;
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}
.set-modal__speed-tip {
  margin-top: var(--sm-space-2);
  margin-bottom: 0;
}
.set-modal__about {
  font-size: var(--sm-font-base);
  margin: 0 0 var(--sm-space-3);
}
.set-modal__path {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: var(--sm-space-3);
  padding-bottom: var(--sm-space-3);
  border-bottom: 1px solid var(--sm-color-border);
}
.set-modal__path-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sm-space-2);
}
.set-modal__path-buttons {
  display: flex;
  flex-shrink: 0;
  gap: 6px;
}
.set-modal__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sm-space-2);
  margin-top: var(--sm-space-3);
}
.set-modal__backup-target {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  margin-top: var(--sm-space-2);
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
  word-break: break-all;
}
.set-modal__label {
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}
.set-modal__value {
  font-size: var(--sm-font-sm);
  line-height: var(--sm-line-base);
  word-break: break-all;
}
.set-modal__channel {
  display: grid;
  grid-template-columns: 72px 140px minmax(0, 1fr);
  gap: var(--sm-space-2);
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
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}
.set-modal__parse-switches {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  margin: 10px 0;
  font-size: var(--sm-font-base);
}
@media (max-width: 720px) {
  .set {
    flex-direction: column;
    height: min(74vh, 640px);
  }
  .set__nav {
    flex: none;
    width: auto;
    flex-direction: row;
    align-items: center;
    overflow-x: auto;
    overflow-y: hidden;
    border-right: none;
    border-bottom: 1px solid var(--sm-color-border);
    padding: var(--sm-space-2);
  }
  .set__search {
    flex: 0 0 160px;
    margin-bottom: 0;
  }
  .set__nav-group {
    display: contents;
  }
  .set__nav-label {
    display: none;
  }
  .set__nav-item {
    width: auto;
    white-space: nowrap;
  }
  .set__nav-desc {
    display: none;
  }
  .set__head {
    padding: var(--sm-space-2) var(--sm-space-3);
  }
  .set__body {
    padding: var(--sm-space-3);
  }
}
</style>
