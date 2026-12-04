import { computed, nextTick, ref, type Ref } from 'vue'
import type { PhotoTimeline as PhotoTimelineData } from '@/domain'

/** 每页条数：后端 keyset 窗口，5 万资源也不再一次性返回。 */
export const PAGE_SIZE = 500

const STREAM_LOAD_THRESHOLD = 800

interface PagingOptions {
  timeline: Ref<PhotoTimelineData | null>
  loading: Ref<boolean>
  fetchPage: (cursor: string) => Promise<PhotoTimelineData>
  afterLoad: () => Promise<void>
  isGrid: () => boolean
  scrollRef: Ref<HTMLElement | null>
  onError: (error: unknown) => void
}

/** 把下一页并入当前时间线：按天去重合并、保持日期倒序、未知时间照片追加到末尾。 */
export function mergeTimeline(
  current: PhotoTimelineData | null,
  page: PhotoTimelineData,
): PhotoTimelineData {
  if (!current) return page
  const days = new Map(current.days.map((day) => [day.date, { ...day, photos: [...day.photos] }]))
  for (const day of page.days) {
    const existing = days.get(day.date)
    if (existing) {
      existing.photos.push(...day.photos)
      existing.count = existing.photos.length
    } else {
      days.set(day.date, day)
    }
  }
  const unknownPhotos = [...current.unknownPhotos, ...page.unknownPhotos]
  return {
    days: [...days.values()].sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0)),
    unknownCount: unknownPhotos.length,
    unknownPhotos,
    total: Math.max(current.total, page.total),
    hasMore: page.hasMore,
    nextCursor: page.nextCursor,
  }
}

/** 时间线 keyset 分页：加载更多、流式布局自动补页、过期请求丢弃。 */
export function useTimelinePaging(options: PagingOptions) {
  const hasMore = ref(false)
  const nextCursor = ref<string | null>(null)
  const loadingMore = ref(false)
  let epoch = 0

  const canLoadMore = computed(() => hasMore.value && nextCursor.value !== null)

  /** 重新加载（筛选/类型变化）时调用，丢弃仍在飞行中的"加载更多"响应。 */
  function reset(): void {
    epoch += 1
    loadingMore.value = false
  }

  function applyPage(result: PhotoTimelineData): void {
    hasMore.value = result.hasMore === true
    nextCursor.value = result.nextCursor ?? null
  }

  /** 流式布局：虚拟列表只在已加载页内滚动，接近底部（或首屏未填满）时请求下一页。 */
  function ensureStreamFilled(): void {
    if (options.isGrid()) return
    const element = options.scrollRef.value
    if (!element || options.loading.value || loadingMore.value || !canLoadMore.value) return
    const nearBottom =
      element.scrollTop + element.clientHeight >= element.scrollHeight - STREAM_LOAD_THRESHOLD
    if (nearBottom || element.scrollHeight <= element.clientHeight + 1) void loadMore()
  }

  function onStreamScroll(): void {
    ensureStreamFilled()
  }

  async function loadMore(): Promise<void> {
    const cursor = nextCursor.value
    if (!cursor || options.loading.value || loadingMore.value || !hasMore.value) return
    const mine = epoch
    loadingMore.value = true
    try {
      const result = await options.fetchPage(cursor)
      if (mine !== epoch) return
      options.timeline.value = mergeTimeline(options.timeline.value, result)
      applyPage(result)
      await options.afterLoad()
    } catch (error) {
      if (mine === epoch) options.onError(error)
    } finally {
      if (mine === epoch) loadingMore.value = false
    }
    if (mine !== epoch) return
    await nextTick()
    ensureStreamFilled()
  }

  return {
    hasMore,
    nextCursor,
    loadingMore,
    canLoadMore,
    applyPage,
    loadMore,
    ensureStreamFilled,
    onStreamScroll,
    reset,
  }
}
