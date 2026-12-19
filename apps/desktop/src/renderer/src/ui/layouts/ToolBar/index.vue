<template>
  <header class="tool-bar">
    <n-input
      class="tool-bar__search"
      size="small"
      clearable
      :placeholder="t('searchResources' /* i18n: 搜索资源 */)"
      :input-props="{ 'aria-label': t('searchResources' /* i18n: 搜索资源 */) }"
      :value="globalQ"
      @update:value="onGlobalQ"
      @keydown.enter.prevent="flushGlobalQ"
    />
    <n-button size="small" type="primary" @click="wizardRef?.open()">
      {{ t('import' /* i18n: 导入 */) }}
    </n-button>
    <n-dropdown trigger="click" :options="addOptions" @select="onAddSelect">
      <n-button size="small">
        {{ t('addWorkDirectory' /* i18n: 添加工作目录 */) }}
      </n-button>
    </n-dropdown>
    <n-dropdown trigger="click" :options="aiOptions" @select="onAISelect">
      <n-button size="small"> AI </n-button>
    </n-dropdown>
    <n-dropdown trigger="click" :options="settingsOptions" @select="onSettingsSelect">
      <n-button size="small">
        {{ t('settings' /* i18n: 设置 */) }}
      </n-button>
    </n-dropdown>
    <RestartBackendButton />
    <div class="tool-bar__spacer" />
    <n-button
      text
      class="tool-bar__privacy"
      :class="{ 'tool-bar__privacy--open': privacyUnlocked }"
      @click="router.push('/vault')"
    >
      {{ privacyLabel }}
    </n-button>
    <BatchBar
      v-if="showCluster"
      :organize-options="batchOrganizeOptions"
      @organize="onOrganizeSelect"
      @scrape="enterScrape"
    />
    <n-button text class="tool-bar__ai-status" @click="router.push('/ai')">
      {{ aiStatusLabel }}
    </n-button>
    <ImportWizard ref="wizardRef" />
    <WorkDirectoryModal v-model:show="workDirectoryOpen" />
    <SettingsModal v-model:show="settingsOpen" :tab="settingsTab" />
    <AssistantChatModal v-model:show="assistantOpen" />
    <CommandPalette
      :open="paletteOpen"
      :commands="commands"
      @update:open="paletteOpen = $event"
      @run="onCommandRun"
    />
    <ScrapeConfirmQueue v-model:show="scrapeOpen" :resource-ids="scrapeIds" />
    <BatchModals
      v-model:collections-show="batchCollectionOpen"
      v-model:categories-show="batchCategoryOpen"
      v-model:characters-show="batchCharacterOpen"
      v-model:persons-show="batchPersonOpen"
      :ids="batchIds"
      :category-type="batchCategoryType"
      @done="onBatchDone"
    />
  </header>
</template>
<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NDropdown, NInput, NPopconfirm, type DropdownOption } from 'naive-ui'
import { storeToRefs } from 'pinia'
import { notify } from '@/application/notify'
import ImportWizard from '@/components/ImportWizard/index.vue'
import type { ImportOpenOptions } from '@/hooks/useLibraryImport'
import WorkDirectoryModal from '@/components/WorkDirectoryModal/index.vue'
import RestartBackendButton from '@/components/RestartBackendButton/index.vue'
import SettingsModal from '@/components/SettingsModal/index.vue'
import AssistantChatModal from '@/components/AssistantChatModal/index.vue'
import { useAssistantConfigured } from '@/hooks/useAssistant'
import ScrapeConfirmQueue from '@/components/ScrapeConfirmQueue/index.vue'
import BatchModals from '@/components/ToolBar/BatchModals.vue'
import BatchBar from '@/components/ToolBar/BatchBar.vue'
import CommandPalette from '@/components/CommandPalette/index.vue'
import { buildCommands, runCommand, type CommandDeps } from '@/application/commands/registry'
import { useCommandPaletteOpener } from '@/application/commands/useCommandPaletteOpener'
import { useShellBatchStore } from '@/application/stores/shellBatch'
import { useThemeStore } from '@/application/stores/theme'
import { useUpdateStore } from '@/application/stores/update'
import { useAIStore } from '@/application/stores/ai'
import { useBrowseQueryStore } from '@/application/stores/browseQuery'
import { useSelectionStore } from '@/application/stores/selection'
import { useLibraryStore } from '@/application/stores/library'
import { usePrivacyStatus } from '@/hooks/usePrivacyStatus'
import { getResource } from '@/infrastructure/http'
import { canScrapeResourceType, type ResourceType } from '@/domain'
import { batchActionAvailability } from '@/domain/batchActions'
const wizardRef = ref<{
  open: (options?: ImportOpenOptions) => void
} | null>(null)
const theme = useThemeStore()
const update = useUpdateStore()
const ai = useAIStore()
const shellBatch = useShellBatchStore()
const selection = useSelectionStore()
const library = useLibraryStore()
const { unlocked: privacyUnlocked } = usePrivacyStatus()
const browse = useBrowseQueryStore()
const scrapeOpen = ref(false)
const scrapeIds = ref<number[]>([])
const settingsOpen = ref(false)
const assistantOpen = ref(false)
const settingsTab = ref('scrape')
const workDirectoryOpen = ref(false)
const route = useRoute()
const router = useRouter()
const { open: paletteOpen } = useCommandPaletteOpener()
const globalQ = ref(browse.q)
let globalTimer: ReturnType<typeof setTimeout> | undefined
const { showCluster, selectedCount, context, batchTypes, selectedTypes } = storeToRefs(shellBatch)
const { enter } = shellBatch
const isTrash = computed(() => context.value === 'trash')
const batchAvailability = computed(() => batchActionAvailability(batchTypes.value))
const privacyLabel = computed(() =>
  privacyUnlocked.value
    ? `${t('privateVault' /* i18n: 隐私库 */)} · ${t('unlocked' /* i18n: 已解锁 */)}`
    : t('privateVault' /* i18n: 隐私库 */),
)
const aiStatusLabel = computed(() => {
  if (ai.jobActive) return t('aiProcessing' /* i18n: AI 处理中 */)
  if (!ai.modelInstalled) return t('aiDisabled' /* i18n: AI 未启用 */)
  if (!ai.status?.dependencyReady) return t('aiDependenciesMissing' /* i18n: AI 依赖缺失 */)
  return ai.indexed > 0
    ? t('aiReady' /* i18n: AI 就绪 */)
    : t('aiPendingIndex' /* i18n: AI 待索引 */)
})
const organizeOptions = computed<DropdownOption[]>(() => {
  const options: DropdownOption[] = [
    {
      label: t('selectMultiple' /* i18n: 批量选择 */),
      key: 'select',
    },
    {
      label: t('addToCollection' /* i18n: 加入合集 */),
      key: 'collections',
      disabled: selectedCount.value === 0,
    },
    {
      label: t('setCategory' /* i18n: 设置分类 */),
      key: 'categories',
      disabled: selectedCount.value === 0,
    },
    {
      label: t('setCharacter' /* i18n: 设置角色 */),
      key: 'characters',
      disabled: selectedCount.value === 0,
    },
    {
      label: t('setCosplayer' /* i18n: 设置扮演者 */),
      key: 'persons',
      disabled: selectedCount.value === 0,
    },
    {
      label: t('fetchMetadata' /* i18n: 获取元数据 */),
      key: 'scrape',
      disabled: selectedCount.value === 0,
    },
  ]
  // 分类按资源类型独立：混选时没有统一目标类型；刮削只对 scrape 能力类型提供。
  // 不适用的动作直接不展示，而不是点了之后逐条失败。
  return options.filter(
    (option) =>
      (option.key !== 'categories' || batchAvailability.value.categories) &&
      (option.key !== 'scrape' || batchAvailability.value.scrape),
  )
})
const batchOrganizeOptions = computed<DropdownOption[]>(() =>
  organizeOptions.value.filter((option) => option.key !== 'select'),
)
const { configured: assistantConfigured, refresh: refreshAssistantConfigured } =
  useAssistantConfigured()
const aiOptions = computed<DropdownOption[]>(() =>
  [
    {
      label: t('aiAssistant' /* i18n: AI 助手 */),
      key: 'ai-assistant',
    },
    {
      label: t('aiCenter' /* i18n: AI 中心 */),
      key: 'ai-center',
    },
    {
      label: t('smartImageSearch' /* i18n: 智能搜图 */),
      key: 'ai-search',
    },
    {
      label: t('modelManagement' /* i18n: 模型管理 */),
      key: 'ai-models',
    },
    {
      label: t('aiTasks' /* i18n: AI 任务 */),
      key: 'ai-jobs',
    },
    {
      label: t('aiSuggestions' /* i18n: AI 建议 */),
      key: 'ai-suggestions',
    },
  ].filter((option) => option.key !== 'ai-assistant' || assistantConfigured.value),
)

const addOptions: DropdownOption[] = [
  {
    label: t('workingDirectory' /* i18n: 工作目录 */),
    key: 'work-directory',
  },
]
function onAddSelect(key: string): void {
  if (key === 'work-directory') workDirectoryOpen.value = true
}
function onOrganizeSelect(key: string): void {
  if (key === 'select') enter()
  else if (key === 'collections') void openBatchCollections()
  else if (key === 'categories') void openBatchCategories()
  else if (key === 'characters') void openBatchCharacters()
  else if (key === 'persons') void openBatchPersons()
  else if (key === 'scrape') void startScrape()
}
function onAISelect(key: string): void {
  if (key === 'ai-assistant') assistantOpen.value = true
  else if (key === 'ai-center') void router.push('/ai')
  else if (key === 'ai-search')
    void router.push({
      path: '/ai',
      query: {
        tab: 'search',
      },
    })
  else if (key === 'ai-models')
    void router.push({
      path: '/ai',
      query: {
        tab: 'models',
      },
    })
  else if (key === 'ai-jobs')
    void router.push({
      path: '/ai',
      query: {
        tab: 'jobs',
      },
    })
  else if (key === 'ai-suggestions')
    void router.push({
      path: '/ai',
      query: {
        tab: 'suggestions',
      },
    })
}
const commandDeps = computed<CommandDeps>(() => ({
  navigate: (path) => void router.push(path),
  openImport: () => wizardRef.value?.open(),
  openWorkDirectory: () => {
    workDirectoryOpen.value = true
  },
  openSettings: () => openSettings(),
  setTheme: (id) => theme.applyBuiltin(id),
  openAi: (key) => onAISelect(key),
  // AI 命令与顶栏 AI 下拉同一来源：标题/可用项都复用现有 aiOptions。
  aiEntries: aiOptions.value.map((option) => ({
    key: String(option.key),
    label: String(option.label),
  })),
}))
const commands = computed(() => buildCommands(commandDeps.value))
function onCommandRun(id: string): void {
  paletteOpen.value = false
  runCommand(id, commandDeps.value)
}
function enterScrape(): void {
  // 已有选中项就直接抓取；否则进入批量选择并说明下一步
  if (selectedCount.value > 0) return void startScrape()
  enter()
  notify.toast.info(
    t(
      'multiSelectEnabledCheckVideosOr' /* i18n: 已进入批量选择：勾选视频或番剧后再点「获取元数据」 */,
    ),
  )
}
const batchCollectionOpen = ref(false)
const batchCategoryOpen = ref(false)
const batchCharacterOpen = ref(false)
const batchPersonOpen = ref(false)
const batchCategoryType = computed<ResourceType>(() => {
  // Search / 合集等混排页没有 route type：按实际选中的唯一类型取分类树，
  // 避免工作目录 / 小说 / 漫画 / 模型等被错误地拿 image 分类去批量添加。
  if (selectedTypes.value.length === 1) return selectedTypes.value[0]
  return (route.params.type as ResourceType) || 'image'
})
const batchIds = computed(() => [...selection.selectedIds])
function openBatchCollections(): void {
  if (selectedCount.value === 0) return
  batchCollectionOpen.value = true
}
function openBatchCategories(): void {
  if (selectedCount.value === 0) return
  batchCategoryOpen.value = true
}
function openBatchCharacters(): void {
  if (selectedCount.value === 0) return
  batchCharacterOpen.value = true
}
function openBatchPersons(): void {
  if (selectedCount.value === 0) return
  batchPersonOpen.value = true
}
function onBatchDone(): void {
  shellBatch.exit()
  library.invalidate({
    collections: true,
    resources: true,
    categories: true,
    tags: true,
    home: true,
  })
}

async function startScrape(): Promise<void> {
  const ids = [...selection.selectedIds]
  if (ids.length === 0) return
  const scrapeable: number[] = []
  for (const id of ids) {
    try {
      const row = await getResource(id)
      if (canScrapeResourceType(row.type)) scrapeable.push(id)
    } catch {
      /* 跳过无法读取的项 */
    }
  }
  if (scrapeable.length === 0) {
    notify.toast.warning(t('theSelectionHasNoVideosOr' /* i18n: 所选没有视频或番剧 */))
    return
  }
  if (scrapeable.length < ids.length) {
    notify.toast.info(
      t('skippedName1ItemsThatAreNot' /* i18n: 已跳过 {name1} 项非视频/番剧 */, {
        name1: ids.length - scrapeable.length,
      }),
    )
  }
  scrapeIds.value = scrapeable
  scrapeOpen.value = true
}
// 顶栏输入只是本地草稿，真源是 browseQuery store 的 q
watch(
  () => browse.q,
  (value) => {
    if (globalQ.value !== value) globalQ.value = value
  },
)
function goGlobalSearch(raw: string): void {
  const q = raw.trim()
  browse.setQuery(q)
  if (!q) {
    if (route.path === '/search') void router.push('/')
    return
  }
  if (route.path === '/search' && route.query.q === q) return
  void router.push({
    path: '/search',
    query: {
      q,
    },
  })
}
function onGlobalQ(value: string): void {
  globalQ.value = value
  if (globalTimer) clearTimeout(globalTimer)
  globalTimer = setTimeout(() => goGlobalSearch(globalQ.value), 300)
}
function flushGlobalQ(): void {
  if (globalTimer) clearTimeout(globalTimer)
  goGlobalSearch(globalQ.value)
}
const themeOptions: DropdownOption[] = [
  {
    label: t('default' /* i18n: 默认 */),
    key: 'default',
  },
  {
    label: t('dark' /* i18n: 暗色 */),
    key: 'dark',
  },
  {
    label: t('chooseFromFile' /* i18n: 从文件选择… */),
    key: 'file',
  },
  {
    label: t('restoreDefaults' /* i18n: 恢复默认 */),
    key: 'reset',
  },
]
const settingsOptions: DropdownOption[] = [
  {
    label: t('settings' /* i18n: 设置 */),
    key: 'settings',
  },
  {
    label: t('theme' /* i18n: 主题 */),
    key: 'theme',
    children: themeOptions,
  },
  {
    label: t('checkForUpdates' /* i18n: 检查更新 */),
    key: 'update',
  },
]
function onSettingsSelect(key: string): void {
  if (key === 'settings') openSettings()
  else if (key === 'update') {
    openSettings('update')
    void update
      .check()
      .then(() => {
        if (update.status.phase === 'unsupported') {
          notify.toast.warning(
            update.status.message ||
              t(
                'thisVersionDoesNotSupportAutomatic' /* i18n: 当前版本不支持自动更新，请手动下载 */,
              ),
          )
        }
      })
      .catch((error) =>
        notify.fromError(error, {
          context: t('checkForUpdates' /* i18n: 检查更新 */),
        }),
      )
  } else void onThemeSelect(key)
}
function openSettings(name = 'scrape'): void {
  settingsTab.value = name
  settingsOpen.value = true
}
function onOpenSettings(event: Event): void {
  const name = (event as CustomEvent<string>).detail
  openSettings(name === 'consume' || name === 'update' ? name : 'scrape')
}
function onOpenImport(event: Event): void {
  const detail = (event as CustomEvent<ImportOpenOptions | undefined>).detail
  wizardRef.value?.open(detail && typeof detail === 'object' ? detail : undefined)
}
onMounted(() => {
  void ai.refresh()
  void refreshAssistantConfigured()
  window.addEventListener('sm:open-settings', onOpenSettings)
  window.addEventListener('sm:open-import', onOpenImport)
  const warning = theme.consumeHydrateWarning()
  if (warning) notify.toast.warning(warning)
})
onUnmounted(() => {
  window.removeEventListener('sm:open-settings', onOpenSettings)
  window.removeEventListener('sm:open-import', onOpenImport)
})
async function onThemeSelect(key: string): Promise<void> {
  if (key === 'default' || key === 'reset') {
    theme.applyBuiltin('default')
    return
  }
  if (key === 'dark') {
    theme.applyBuiltin('dark')
    return
  }
  if (key === 'file') {
    const error = await theme.pickFile()
    if (error)
      notify.fromError(new Error(error), {
        context: t('applyTheme' /* i18n: 应用主题 */),
      })
  }
}
</script>

<style scoped lang="less">
.tool-bar {
  height: 48px;
  background-color: var(--sm-color-bg-surface);
  color: var(--sm-color-text);
  border-bottom: 1px solid var(--sm-color-border);
  display: flex;
  align-items: center;
  padding: 0 var(--sm-space-4);
  gap: var(--sm-space-2);
}
.tool-bar__search {
  flex: 0 1 320px;
  width: 320px;
  min-width: 180px;
}

.tool-bar__spacer {
  flex: 1;
  min-width: 0;
}

.tool-bar__ai-status,
.tool-bar__privacy {
  flex-shrink: 0;
  color: var(--sm-color-text-muted);
  font-size: 11px;
}

.tool-bar__privacy--open {
  color: var(--sm-color-primary);
}

.tool-bar__batch {
  position: fixed;
  left: 50%;
  bottom: 16px;
  z-index: var(--sm-z-badge);
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  max-width: calc(100vw - 40px);
  overflow-x: auto;
  padding: 8px 12px;
  border: 1px solid var(--sm-color-border);
  border-radius: 10px;
  background: color-mix(in srgb, var(--sm-color-bg-surface) 94%, transparent);
  box-shadow: var(--sm-shadow-card);
  transform: translateX(-50%);
  font-size: 13px;
  color: var(--sm-color-text);
}

.tool-bar__tag-input {
  width: 160px;
}

.tool-bar__batch-hint {
  color: var(--sm-color-text-muted);
  font-size: 11px;
  white-space: nowrap;
}

.tool-bar__tag-chips {
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  opacity: 0.8;
}

.tool-bar__collection-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.tool-bar__collection-hint {
  margin: 0;
  font-size: 12px;
  opacity: 0.7;
}

.tool-bar__collection-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
</style>
