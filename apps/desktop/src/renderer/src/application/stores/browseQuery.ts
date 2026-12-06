import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import 'pinia-plugin-persistedstate'
import {
  allowedSortKeys,
  emptyMediaFilter,
  normalizeMediaFilter,
  type MediaFilter,
  type ResourceStatus,
  type ResourceType,
  type ViewMode,
} from '@/domain'

export type BrowseSession = {
  q: string
  sort: string
  order: 'asc' | 'desc'
  tagIds: number[]
  characterIds: number[]
  personIds: number[]
  categoryIds: number[]
  uncategorized: boolean
  view: ViewMode
  savedViewId: number | null
  /** 主库默认隐藏合集成员；true 时显示 */
  includeCollected: boolean
  /** 视频等类型的高级媒资筛选 */
  media: MediaFilter
}

export function defaultSession(): BrowseSession {
  return {
    q: '',
    sort: 'createdAt',
    order: 'desc',
    tagIds: [],
    characterIds: [],
    personIds: [],
    categoryIds: [],
    uncategorized: false,
    view: 'grid',
    savedViewId: null,
    includeCollected: false,
    media: emptyMediaFilter(),
  }
}

export function browseScopeKey(type?: ResourceType, status?: ResourceStatus): string {
  if (status === 'trashed') return 'scope:trash'
  if (!type) return 'scope:all'
  return `type:${type}`
}

export const useBrowseQueryStore = defineStore(
  'browseQuery',
  () => {
    const sessions = ref<Record<string, BrowseSession>>({})

    function ensure(type?: ResourceType, status?: ResourceStatus): BrowseSession {
      const key = browseScopeKey(type, status)
      if (!sessions.value[key]) {
        sessions.value[key] = defaultSession()
      }
      const current = sessions.value[key]
      // 兼容旧持久化数据
      if (!Array.isArray(current.categoryIds)) current.categoryIds = []
      if (!Array.isArray(current.characterIds)) current.characterIds = []
      if (!Array.isArray(current.personIds)) current.personIds = []
      if (current.uncategorized === undefined) current.uncategorized = false
      if (!current.view) current.view = 'grid'
      if (current.savedViewId === undefined) current.savedViewId = null
      current.media = normalizeMediaFilter(current.media)
      const allowed = allowedSortKeys(status === 'trashed' ? undefined : type)
      if (!allowed.some((key) => key === current.sort)) {
        current.sort = 'createdAt'
      }
      return current
    }

    function patch(
      type: ResourceType | undefined,
      status: ResourceStatus | undefined,
      partial: Partial<BrowseSession>,
    ): void {
      const key = browseScopeKey(type, status)
      const current = ensure(type, status)
      sessions.value[key] = { ...current, ...partial }
    }

    function reset(
      type: ResourceType | undefined,
      status: ResourceStatus | undefined,
      keepView = true,
    ): void {
      const key = browseScopeKey(type, status)
      const previousView = sessions.value[key]?.view ?? 'grid'
      sessions.value[key] = {
        ...defaultSession(),
        view: keepView ? previousView : 'grid',
      }
    }

    /** 全局搜索词：复用 scope:all 的 session.q，作为全应用唯一真源。 */
    const q = computed(() => ensure(undefined, undefined).q)

    /** 写入全局搜索词（唯一写入入口）。 */
    function setQuery(value: string): void {
      patch(undefined, undefined, { q: value })
    }

    return { sessions, q, ensure, patch, reset, setQuery }
  },
  { persist: { pick: ['sessions'] } },
)
