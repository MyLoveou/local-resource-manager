<template>
  <n-modal
    :show="show"
    preset="card"
    :title="t('5a95df08f8d1e595')"
    style="width: 640px"
    @update:show="onShow"
  >
    <n-tabs
      type="line"
      display-directive="show"
      :value="activeTab"
      @update:value="activeTab = $event"
    >
      <n-tab-pane name="scrape" :tab="t('30a1b98cbc6eb7d1')">
        <p v-if="view?.scrape.tmdb.envLocked" class="set-modal__hint">
          {{ t('39d641cd294bf244') }}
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
          {{ t('ccf7a225d08bc4f9') }}
        </p>
        <n-form-item :label="t('93dce8e8a6e54a50')">
          <n-input
            v-model:value="bangumiToken"
            type="password"
            show-password-on="click"
            :disabled="busy || view?.scrape.bangumi.envLocked"
            :placeholder="bangumiPlaceholder"
          />
        </n-form-item>
        <p v-if="view?.scrape.mikan.envLocked" class="set-modal__hint">
          {{ t('a5902f030bdfad3b') }}
        </p>
        <n-form-item :label="t('8fff62aab75067e4')">
          <n-input v-model:value="mikanUrl" :disabled="busy || view?.scrape.mikan.envLocked" />
        </n-form-item>
        <n-button size="small" type="primary" :loading="busy" @click="saveScrape">
          {{ t('9fe16103b2e338ac') }}
        </n-button>
      </n-tab-pane>
      <n-tab-pane name="system" :tab="t('761166e30fd6d173')">
        <SystemPathsPanel :view="view" @update:view="view = $event" />
      </n-tab-pane>
      <n-tab-pane name="consume" :tab="t('e79c7889f66d4ce5')">
        <p class="set-modal__hint">
          {{ t('4f8aa6081c22e6d7') }}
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
            :placeholder="t('be60e46743027553')"
            :disabled="busy"
            @update:value="(value: string) => setCommand(row.type, value)"
          />
        </div>
        <n-button size="small" type="primary" :loading="busy" @click="saveConsume">
          {{ t('9fe16103b2e338ac') }}
        </n-button>
      </n-tab-pane>
      <n-tab-pane name="watch" :tab="t('ea7759bb9429e260')">
        <p v-if="watchEnvLocked" class="set-modal__hint">
          {{ t('7a04e61441da8680') }}
        </p>
        <p v-else class="set-modal__hint">
          {{ t('4a946761c8fb0710') }}
        </p>
        <div v-for="row in watchRows" :key="row.type" class="set-modal__watch">
          <div class="set-modal__watch-head">
            <div class="set-modal__label">
              {{ row.label }}
            </div>
            <n-button size="tiny" :disabled="busy || watchEnvLocked" @click="addWatchDir(row.type)">
              {{ t('d8c279d49d279377') }}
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
              t('0e37794d4590895d')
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
          {{ t('9fe16103b2e338ac') }}
        </n-button>
      </n-tab-pane>
      <n-tab-pane name="parse" :tab="t('c643d5a120b2ba93')">
        <p class="set-modal__hint">
          {{ t('c7f855a27eafe4f6') }}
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
          <span>{{ t('5e54d8a6b80f32dd') }}</span>
        </div>
        <div class="set-modal__parse-switches">
          <n-switch
            :value="parseAutoCollection"
            :disabled="busy"
            @update:value="parseAutoCollection = $event"
          />
          <span>{{ t('f8bb949fe07ec2a5') }}</span>
        </div>
        <n-button size="small" type="primary" :loading="busy" @click="saveParse">
          {{ t('9fe16103b2e338ac') }}
        </n-button>
      </n-tab-pane>
      <n-tab-pane name="update" :tab="t('c1a5e842390650eb')">
        <p class="set-modal__hint">
          {{ t('20e741195461bf16') }}{{ update.status.currentVersion || '—' }}
        </p>
        <p class="set-modal__hint">{{ t('fe3900b31b3cc8ef') }}{{ updatePhaseLabel }}</p>
        <n-progress
          v-if="update.status.phase === 'downloading'"
          type="line"
          :percentage="update.status.percent ?? 0"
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
            {{ t('8d48fb38980ce3c3') }}
          </n-button>
          <n-button
            v-if="update.status.phase === 'available'"
            size="small"
            type="primary"
            @click="update.download()"
          >
            {{ t('f8d43689bb6caf10') }}
          </n-button>
          <n-button
            v-if="update.status.phase === 'downloaded'"
            size="small"
            type="primary"
            @click="update.install()"
          >
            {{ t('e6e7276d11d97ca5') }}
          </n-button>
          <n-button v-if="showManualDownload" size="small" quaternary @click="openReleasePage">
            {{ t('48696fe112593132') }}
          </n-button>
        </div>
        <p class="set-modal__hint set-modal__speed-tip">
          {{ t('1114a8822973f793') }}
        </p>
      </n-tab-pane>
    </n-tabs>
  </n-modal>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, ref, watch } from 'vue'
import {
  NButton,
  NFormItem,
  NInput,
  NModal,
  NProgress,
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
      return t('66bbccbe28df4060')
    case 'checking':
      return t('4fe264dd1cb2f89c')
    case 'available':
      return t('2427a8e54ef52531', {
        name1: status.version ?? '',
      })
    case 'downloading':
      return t('d7cb6bd79356192b', {
        name1: status.percent ?? 0,
      })
    case 'downloaded':
      return t('7b30f557a2b8572a')
    case 'up-to-date':
      return t('ead6b3485132999d')
    case 'error':
      return status.message || t('b0f028b19643baff')
    case 'unsupported':
      return status.message || t('c1f3e7b6c6740c44')
    default:
      return status.phase
  }
})
const RELEASE_PAGE = 'https://github.com/MyLoveou/local-resource-manager/releases/latest'
function formatBytes(value = 0): string {
  if (value <= 0) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  const index = Math.min(Math.floor(Math.log(value) / Math.log(1024)), units.length - 1)
  const size = value / 1024 ** index
  return `${size >= 100 || index === 0 ? size.toFixed(0) : size.toFixed(1)} ${units[index]}`
}
function formatDuration(seconds: number): string {
  const total = Math.max(0, Math.round(seconds))
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const rest = total % 60
  if (hours > 0)
    return `${hours}:${String(minutes).padStart(2, '0')}:${String(rest).padStart(2, '0')}`
  return `${minutes}:${String(rest).padStart(2, '0')}`
}
const updateProgressDetail = computed(() => {
  const { transferred, total, bytesPerSecond } = update.status
  if (!transferred) return t('74c890db3fe92533')
  const parts = [`${formatBytes(transferred)}${total ? ` / ${formatBytes(total)}` : ''}`]
  if (bytesPerSecond && bytesPerSecond > 0) {
    parts.push(`${formatBytes(bytesPerSecond)}/s`)
    if (total && total > transferred) {
      parts.push(
        t('a1124255380d3806', {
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
      notify.toast.warning(update.status.message || t('98deb6ffbd0b882f'))
    }
  } catch (error) {
    notify.fromError(error, {
      context: t('8d48fb38980ce3c3'),
    })
  }
}
async function openReleasePage(): Promise<void> {
  const api = window.electron
  if (!api?.openExternal) {
    notify.toast.error(t('257c321ebb12e6ac'))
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
  embedded: t('a0684f81b1c3628b'),
  system: t('2cedd64685421939'),
  command: t('81e77ed404bb186a'),
  workbench: t('9798d7599d82475e'),
}
const tmdbPlaceholder = computed(() =>
  view.value?.scrape.tmdb.configured
    ? t('3c3d45649defebae', {
        name1: view.value.scrape.tmdb.hint ?? '',
      }).trim()
    : t('1e0d38e3b73721de'),
)
const bangumiPlaceholder = computed(() =>
  view.value?.scrape.bangumi.configured
    ? t('3c3d45649defebae', {
        name1: view.value.scrape.bangumi.hint ?? '',
      }).trim()
    : t('a63e5fc489d51243'),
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
      context: t('50cae01e79f9a810'),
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
    notify.toast.info(t('9ffa96e0f4145270'))
    return
  }
  busy.value = true
  try {
    view.value = await patchScrapeSettings(body)
    tmdbKey.value = ''
    bangumiToken.value = ''
    mikanUrl.value = view.value.scrape.mikan.baseUrl
    notify.toast.success(t('ad7ec2fa3f986672'))
  } catch (error) {
    notify.fromError(error, {
      context: t('bae8dd5fe2dc4361'),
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
    notify.toast.success(t('ad7ec2fa3f986672'))
  } catch (error) {
    notify.fromError(error, {
      context: t('0eb8811f2b1d4593'),
    })
  } finally {
    busy.value = false
  }
}
async function addWatchDir(type: string): Promise<void> {
  const api = window.electron
  if (!api?.selectDirectory) {
    notify.toast.error(t('1ae145b943e11eff'))
    return
  }
  const result = await api.selectDirectory()
  // 用户取消选择不提示
  if (!result) return
  const current = watchDirs.value[type] ?? []
  if (current.includes(result)) {
    notify.toast.info(t('6cebde10ff8e3867'))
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
    notify.toast.success(t('ca0f5f39d5530433'))
  } catch (error) {
    notify.fromError(error, {
      context: t('3f4332e341a5cabe'),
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
    notify.toast.success(t('ad7ec2fa3f986672'))
  } catch (error) {
    notify.fromError(error, {
      context: t('ed47c8774af370d2'),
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
