import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { useSelectionStore } from '@/application/stores/selection'
import type { ResourceType } from '@/domain'
import type { BatchFailureDetail, BatchFailureGroup } from '@/domain/batchFailures'
import type { ResourceBatchAction } from '@/infrastructure/http'

export type ShellBatchContext = 'browse' | 'trash' | 'private'

type ShellBatchBindings = {
  emptyTrash: () => Promise<void>
  selectAll: () => Promise<void>
  runBatch: (
    action: ResourceBatchAction,
    tagNames?: string[],
    categoryIds?: number[],
    characterIds?: number[],
    personIds?: number[],
  ) => Promise<boolean>
}

export const useShellBatchStore = defineStore('shellBatch', () => {
  const selection = useSelectionStore()
  const bound = ref(false)
  const context = ref<ShellBatchContext>('browse')
  const total = ref(0)
  const busy = ref(false)
  const message = ref('')
  const batchMode = ref(false)
  /** 当前选中的资源类型（由 ResourceBrowser 依据已加载 item 计算），用于批量条按类型收敛动作 */
  const selectedTypes = ref<ResourceType[]>([])
  /** 当前 ResourceBrowser 的页面类型（混排页为空），无选中项时也按它判断动作是否适用 */
  const pageType = ref<ResourceType | null>(null)
  /** 最近一次批量的失败明细（前 N 条）与其余原因聚合，随 message 一起展示 */
  const failureDetails = ref<BatchFailureDetail[]>([])
  const failureGroups = ref<BatchFailureGroup[]>([])
  let bindings: ShellBatchBindings | null = null
  let generation = 0

  const selectedCount = computed(() => selection.selectedIds.length)
  const showCluster = computed(() => bound.value && (total.value > 0 || batchMode.value))
  /** 判断批量动作适用范围时使用：优先实际选中的类型，否则退回当前页面类型 */
  const batchTypes = computed<ResourceType[]>(() =>
    selectedTypes.value.length > 0 ? selectedTypes.value : pageType.value ? [pageType.value] : [],
  )

  function bind(
    next: { context: ShellBatchContext; pageType?: ResourceType | null } & ShellBatchBindings,
  ): void {
    bindings = {
      emptyTrash: next.emptyTrash,
      selectAll: next.selectAll,
      runBatch: next.runBatch,
    }
    bound.value = true
    context.value = next.context
    pageType.value = next.pageType ?? null
  }

  function setTotal(value: number): void {
    total.value = value
  }

  function setSelectedTypes(types: ResourceType[]): void {
    selectedTypes.value = [...new Set(types)]
  }

  function setFailures(details: BatchFailureDetail[], groups: BatchFailureGroup[]): void {
    failureDetails.value = details
    failureGroups.value = groups
  }

  /** 其他批量入口（如合集弹窗）写入提示时清掉上一次的失败明细，避免错配 */
  function setMessage(text: string): void {
    message.value = text
    setFailures([], [])
  }

  function unbind(): void {
    generation += 1
    batchMode.value = false
    bound.value = false
    total.value = 0
    busy.value = false
    message.value = ''
    selectedTypes.value = []
    pageType.value = null
    setFailures([], [])
    bindings = null
    selection.clear()
  }

  function isLive(ticket: number): boolean {
    return bound.value && ticket === generation
  }

  function ticket(): number {
    return generation
  }

  function enter(): void {
    message.value = ''
    setFailures([], [])
    selectedTypes.value = []
    selection.clear()
    batchMode.value = true
  }

  function exit(): void {
    batchMode.value = false
    selectedTypes.value = []
    selection.clear()
  }

  async function emptyTrash(): Promise<void> {
    await bindings?.emptyTrash()
  }

  async function selectAll(): Promise<void> {
    await bindings?.selectAll()
  }

  async function runBatch(
    action: ResourceBatchAction,
    tagNames?: string[],
    categoryIds?: number[],
    characterIds?: number[],
    personIds?: number[],
  ): Promise<boolean> {
    return (
      (await bindings?.runBatch(action, tagNames, categoryIds, characterIds, personIds)) ?? false
    )
  }

  return {
    bound,
    context,
    total,
    busy,
    message,
    batchMode,
    selectedCount,
    showCluster,
    selectedTypes,
    pageType,
    batchTypes,
    failureDetails,
    failureGroups,
    bind,
    setTotal,
    setSelectedTypes,
    setFailures,
    setMessage,
    unbind,
    ticket,
    isLive,
    enter,
    exit,
    emptyTrash,
    selectAll,
    runBatch,
  }
})
