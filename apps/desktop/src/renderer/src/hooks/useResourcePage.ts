/**
 * 资源分页状态机：首屏替换、触底 keyset 追加、resourceRevision 变化重拉第一页。
 */
import {
  computed,
  onBeforeUnmount,
  onMounted,
  ref,
  toValue,
  watch,
  type MaybeRefOrGetter,
} from 'vue'
import { getResources, invalidateResourceCache } from '@/infrastructure/http'
import { useLibraryStore } from '@/application/stores/library'
import type {
  CollectionCardData,
  MediaFilter,
  Resource,
  ResourceStatus,
  ResourceType,
} from '@/domain'
import { emptyMediaFilter, mediaFilterParams } from '@/domain'
import { isResourceSortKey } from '@/domain/libraryTypes'

const DEFAULT_LIMIT = 80

export function useResourcePage(options: {
  type?: MaybeRefOrGetter<ResourceType | undefined>
  status?: MaybeRefOrGetter<ResourceStatus | undefined>
  q?: MaybeRefOrGetter<string>
  sort?: MaybeRefOrGetter<string>
  order?: MaybeRefOrGetter<'asc' | 'desc'>
  tagIds?: MaybeRefOrGetter<number[]>
  characterIds?: MaybeRefOrGetter<number[]>
  personIds?: MaybeRefOrGetter<number[]>
  categoryIds?: MaybeRefOrGetter<number[]>
  uncategorized?: MaybeRefOrGetter<boolean>
  includeCollected?: MaybeRefOrGetter<boolean>
  takenDate?: MaybeRefOrGetter<string | undefined>
  untimed?: MaybeRefOrGetter<boolean>
  timelineVisible?: MaybeRefOrGetter<boolean | undefined>
  timelineMedia?: MaybeRefOrGetter<boolean>
  /** 只列隐私库里的资源（需解锁态） */
  private?: MaybeRefOrGetter<boolean>
  /** 高级媒资筛选（视频） */
  media?: MaybeRefOrGetter<MediaFilter | undefined>
  limit?: number
}) {
  const items = ref<(Resource | CollectionCardData)[]>([])
  const total = ref(0)
  const hasMore = ref(true)
  const loading = ref(false)
  const loadingMore = ref(false)
  const error = ref<unknown>(null)

  let requestId = 0
  let inflight: Promise<void> | null = null
  let inflightAppend = false
  let active: AbortController | null = null
  let cursorKey: string | undefined
  let cursorId: number | undefined
  const limit = options.limit ?? DEFAULT_LIMIT
  const type = computed(() => toValue(options.type))
  const status = computed(() => toValue(options.status) ?? 'active')
  const q = computed(() => toValue(options.q) ?? '')
  const sort = computed(() => {
    const value = toValue(options.sort)
    return isResourceSortKey(value) ? value : 'createdAt'
  })
  const order = computed(() => toValue(options.order) ?? 'desc')
  const tagIds = computed(() => toValue(options.tagIds) ?? [])
  const characterIds = computed(() => toValue(options.characterIds) ?? [])
  const personIds = computed(() => toValue(options.personIds) ?? [])
  const categoryIds = computed(() => toValue(options.categoryIds) ?? [])
  const uncategorized = computed(() => toValue(options.uncategorized) ?? false)
  const includeCollected = computed(() => toValue(options.includeCollected) ?? false)
  const takenDate = computed(() => toValue(options.takenDate))
  const untimed = computed(() => toValue(options.untimed) ?? false)
  const timelineVisible = computed(() => toValue(options.timelineVisible))
  const timelineMedia = computed(() => toValue(options.timelineMedia) ?? false)
  const onlyPrivate = computed(() => toValue(options.private) ?? false)
  const media = computed(() => toValue(options.media) ?? emptyMediaFilter())
  const mediaParams = computed(() => mediaFilterParams(media.value))

  function beginRequest(): AbortController {
    active?.abort()
    active = new AbortController()
    return active
  }

  function isCancelled(err: unknown): boolean {
    const name = (err as { name?: string } | null)?.name
    return name === 'AbortError' || name === 'CanceledError'
  }

  async function fetchPage(append: boolean): Promise<void> {
    const run = runFetch(append)
    inflight = run
    inflightAppend = append
    try {
      await run
    } finally {
      if (inflight === run) {
        inflight = null
        inflightAppend = false
      }
    }
  }

  async function runFetch(append: boolean): Promise<void> {
    const id = ++requestId
    const request = beginRequest()
    loading.value = true
    loadingMore.value = append
    error.value = null
    try {
      const page = await getResources(
        {
          type: type.value,
          status: status.value,
          limit,
          sort: sort.value,
          order: order.value,
          q: q.value.trim() || undefined,
          tagIds: tagIds.value.length ? tagIds.value : undefined,
          characterIds: characterIds.value.length ? characterIds.value : undefined,
          personIds: personIds.value.length ? personIds.value : undefined,
          categoryIds: categoryIds.value.length ? categoryIds.value : undefined,
          uncategorized: uncategorized.value,
          includeCollected: includeCollected.value,
          takenDate: takenDate.value,
          untimed: untimed.value,
          timelineVisible: timelineVisible.value,
          timelineMedia: timelineMedia.value,
          private: onlyPrivate.value || undefined,
          includeTotal: !append,
          ...mediaParams.value,
          afterKey: append ? cursorKey : undefined,
          afterId: append ? cursorId : undefined,
        },
        request.signal,
      )
      if (id !== requestId) return
      if (page.total !== null && page.total !== undefined) total.value = page.total
      hasMore.value = page.hasMore
      if (append) {
        const seen = new Set(items.value.map((item) => item.id))
        items.value = [
          ...items.value,
          ...page.items.filter((item) => item.id !== undefined && !seen.has(item.id)),
        ]
      } else {
        items.value = page.items
      }
      const last = items.value[items.value.length - 1]
      cursorKey = page.nextKey ?? undefined
      cursorId = page.nextId ?? last?.id
    } catch (err) {
      if (isCancelled(err) || id !== requestId) return
      error.value = err
      if (!append) {
        items.value = []
        total.value = 0
        hasMore.value = false
      }
    } finally {
      if (id === requestId) {
        loading.value = false
        loadingMore.value = false
      }
    }
  }

  async function reset(): Promise<void> {
    hasMore.value = true
    cursorKey = undefined
    cursorId = undefined
    await fetchPage(false)
  }

  /** 监视导入软刷新：重拉首页，只把新项插到列表头部，保留浏览位置。 */
  async function refreshTop(): Promise<void> {
    const id = ++requestId
    const request = beginRequest()
    loading.value = true
    error.value = null
    try {
      const page = await getResources(
        {
          type: type.value,
          status: status.value,
          limit,
          sort: sort.value,
          order: order.value,
          q: q.value.trim() || undefined,
          tagIds: tagIds.value.length ? tagIds.value : undefined,
          characterIds: characterIds.value.length ? characterIds.value : undefined,
          personIds: personIds.value.length ? personIds.value : undefined,
          categoryIds: categoryIds.value.length ? categoryIds.value : undefined,
          uncategorized: uncategorized.value,
          includeCollected: includeCollected.value,
          takenDate: takenDate.value,
          untimed: untimed.value,
          timelineVisible: timelineVisible.value,
          timelineMedia: timelineMedia.value,
          private: onlyPrivate.value || undefined,
          includeTotal: true,
          ...mediaParams.value,
        },
        request.signal,
      )
      if (id !== requestId) return
      if (page.total !== null && page.total !== undefined) total.value = page.total
      hasMore.value = page.hasMore
      const seen = new Set(items.value.map((item) => item.id))
      const fresh = page.items.filter((item) => item.id !== undefined && !seen.has(item.id))
      if (fresh.length) {
        items.value = [...fresh, ...items.value]
      }
    } catch (err) {
      if (isCancelled(err) || id !== requestId) return
      error.value = err
    } finally {
      if (id === requestId) {
        loading.value = false
        loadingMore.value = false
      }
    }
  }

  async function loadMore(): Promise<void> {
    const waitingAppend = inflight != null && inflightAppend
    if (inflight) await inflight
    if (waitingAppend) return
    if (!hasMore.value || loading.value) return
    await fetchPage(true)
  }

  onMounted(() => {
    void reset()
  })

  onBeforeUnmount(() => {
    active?.abort()
  })

  const library = useLibraryStore()
  watch(
    () => library.resourceRevision(type.value),
    () => {
      invalidateResourceCache()
      void reset()
    },
  )

  watch(
    () => library.patchedResource,
    (row) => {
      if (!row) return
      const index = items.value.findIndex((item) => item.id === row.id)
      if (index >= 0) items.value[index] = row
    },
  )

  watch(
    () => library.watchRevision,
    () => {
      invalidateResourceCache()
      if (
        type.value === undefined ||
        library.watchType === null ||
        library.watchType === type.value
      ) {
        void refreshTop()
      }
    },
  )

  watch(
    [
      type,
      q,
      sort,
      order,
      tagIds,
      characterIds,
      personIds,
      categoryIds,
      uncategorized,
      includeCollected,
      takenDate,
      untimed,
      timelineVisible,
      timelineMedia,
      onlyPrivate,
      () => JSON.stringify(media.value),
    ],
    () => {
      void reset()
    },
  )

  return {
    items,
    total,
    hasMore,
    loading,
    loadingMore,
    error,
    reset,
    refreshTop,
    loadMore,
  }
}
