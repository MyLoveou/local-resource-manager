import { computed, onScopeDispose, ref } from 'vue'
import { scanAIDuplicates, type AIDuplicateScanItem } from '@/infrastructure/http'
import { batchResources } from '@/infrastructure/http/resources'
import { useLibraryStore } from '@/application/stores/library'
export { resolveLibraryMediaUrl } from '@/infrastructure/http/mediaUrl'

export type DuplicateScanItem = AIDuplicateScanItem
export type DuplicateScanGroup = DuplicateScanItem[]
/** 汉明距离阈值取值范围：4 很严格，16 很宽松 */
export const DUPLICATE_THRESHOLD_MIN = 4
export const DUPLICATE_THRESHOLD_MAX = 16
export const DUPLICATE_THRESHOLD_DEFAULT = 8

function clampThreshold(value: number): number {
  return Math.min(DUPLICATE_THRESHOLD_MAX, Math.max(DUPLICATE_THRESHOLD_MIN, Math.round(value)))
}

function describeError(error: unknown): string {
  return error instanceof Error ? error.message : String(error)
}

export function useDuplicateScan() {
  const library = useLibraryStore()
  const groups = ref<DuplicateScanGroup[]>([])
  /** 当前滑杆上的阈值（可能还没应用到结果） */
  const threshold = ref(DUPLICATE_THRESHOLD_DEFAULT)
  /** 当前 groups 实际使用的阈值；null 表示还没扫描过 */
  const scannedThreshold = ref<number | null>(null)
  const scanned = ref(0)
  const failed = ref(0)
  const selected = ref<number[]>([])
  const scanning = ref(false)
  const trashing = ref(false)
  const busy = computed(() => scanning.value || trashing.value)
  const error = ref('')
  /** 扫描已用秒数：后端没有进度回传，用计时器给用户一个「还在跑」的反馈 */
  const elapsed = ref(0)
  let ticker: ReturnType<typeof setInterval> | null = null

  const selectedSet = computed(() => new Set(selected.value))
  const selectedCount = computed(() => selected.value.length)
  /** 有选中项的分组（「整组移入回收站」只作用于这些组） */
  const selectedGroups = computed(() =>
    groups.value.filter((group) => group.some((item) => selectedSet.value.has(item.id))),
  )
  /** 「保留选中」时要清理的图片：选中组里没被选中的那些 */
  const keepSelectedTargets = computed(() =>
    selectedGroups.value.flatMap((group) =>
      group.filter((item) => !selectedSet.value.has(item.id)).map((item) => item.id),
    ),
  )
  /** 「整组移入回收站」要清理的图片：命中组的所有成员 */
  const wholeGroupTargets = computed(() =>
    selectedGroups.value.flatMap((group) => group.map((item) => item.id)),
  )
  const hasScan = computed(() => scannedThreshold.value !== null)
  const thresholdChanged = computed(
    () => scannedThreshold.value !== null && scannedThreshold.value !== threshold.value,
  )

  function startTimer(): void {
    stopTimer()
    elapsed.value = 0
    ticker = setInterval(() => {
      elapsed.value += 1
    }, 1000)
  }

  function stopTimer(): void {
    if (ticker !== null) {
      clearInterval(ticker)
      ticker = null
    }
  }

  onScopeDispose(stopTimer)

  async function fetchGroups(distance: number): Promise<void> {
    const data = await scanAIDuplicates(distance)
    groups.value = data.groups
    scanned.value = data.scanned
    failed.value = data.failed
    scannedThreshold.value = distance
    selected.value = []
  }

  /** 按当前阈值扫描全库；返回是否成功（失败时 error 有值） */
  async function scan(): Promise<boolean> {
    if (busy.value) return false
    const distance = clampThreshold(threshold.value)
    threshold.value = distance
    scanning.value = true
    error.value = ''
    selected.value = []
    startTimer()
    try {
      await fetchGroups(distance)
      return true
    } catch (e) {
      error.value = describeError(e)
      return false
    } finally {
      stopTimer()
      scanning.value = false
    }
  }

  /** 删除成功后重扫一次拿最新分组；重扫失败只记 error，不回滚已完成的删除 */
  async function refreshAfterTrash(): Promise<void> {
    scanning.value = true
    error.value = ''
    startTimer()
    try {
      await fetchGroups(scannedThreshold.value ?? clampThreshold(threshold.value))
    } catch (e) {
      error.value = describeError(e)
    } finally {
      stopTimer()
      scanning.value = false
    }
  }

  async function runTrash(targets: number[]): Promise<{ ok: number; failed: number }> {
    if (!targets.length || busy.value) return { ok: 0, failed: 0 }
    trashing.value = true
    error.value = ''
    try {
      const result = await batchResources('trash', targets)
      if (result.ok.length) {
        library.invalidate({ resources: ['image'], home: true })
        await refreshAfterTrash()
      }
      return { ok: result.ok.length, failed: result.failed.length }
    } catch (e) {
      error.value = describeError(e)
      return { ok: 0, failed: targets.length }
    } finally {
      trashing.value = false
    }
  }

  /** 保留每个命中组里选中的图片，把该组其余图片移入回收站；返回 null 表示没有可执行目标 */
  async function trashKeepSelected(): Promise<{ ok: number; failed: number } | null> {
    if (!keepSelectedTargets.value.length || busy.value) return null
    return runTrash([...keepSelectedTargets.value])
  }

  /** 把选中图片所在重复组的所有成员移入回收站；返回 null 表示没有可执行目标 */
  async function trashWholeGroups(): Promise<{ ok: number; failed: number } | null> {
    if (!wholeGroupTargets.value.length || busy.value) return null
    return runTrash([...wholeGroupTargets.value])
  }

  function isGroupFullySelected(group: DuplicateScanGroup): boolean {
    return group.every((item) => selectedSet.value.has(item.id))
  }

  function toggleGroup(group: DuplicateScanGroup): void {
    if (isGroupFullySelected(group)) {
      const ids = new Set(group.map((item) => item.id))
      selected.value = selected.value.filter((id) => !ids.has(id))
    } else {
      selected.value = [...new Set([...selected.value, ...group.map((item) => item.id)])]
    }
  }

  function clearSelection(): void {
    selected.value = []
  }

  return {
    groups,
    threshold,
    scannedThreshold,
    scanned,
    failed,
    selected,
    selectedCount,
    selectedGroups,
    keepSelectedTargets,
    wholeGroupTargets,
    scanning,
    trashing,
    busy,
    elapsed,
    error,
    hasScan,
    thresholdChanged,
    scan,
    trashKeepSelected,
    trashWholeGroups,
    isGroupFullySelected,
    toggleGroup,
    clearSelection,
  }
}
