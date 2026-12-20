/**
 * 库工作区：浏览筛选、分类树与 URL 同步。
 *
 * 页面的能力域判断仍留在 domain（模板直接使用），这里只收敛 store 与通知。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { notify } from '@/application/notify'
import { useBrowseQueryStore } from '@/application/stores/browseQuery'
import { useCategoryTreeStore } from '@/application/stores/categoryTree'
import { useLibraryStore } from '@/application/stores/library'
import { usePrivacyStore } from '@/application/stores/privacy'
import { useSelectionStore } from '@/application/stores/selection'
import { useSectionVisibilityStore } from '@/application/stores/sectionVisibility'
import { profileFor } from '@/domain'
import type { ResourceType } from '@/domain'
import { capabilityFor } from '@/domain/capabilities'
import type { TypeNavKey } from '@/domain/capabilities'
import { t } from '@/i18n'

export function useLibraryWorkspace() {
  const route = useRoute()
  const router = useRouter()
  const browse = useBrowseQueryStore()
  const categoryStore = useCategoryTreeStore()
  const library = useLibraryStore()
  const privacy = usePrivacyStore()
  const selection = useSelectionStore()
  const sectionVisibility = useSectionVisibilityStore()
  const manageOpen = ref(false)
  const manageParentId = ref<number | null>(null)
  let hydrating = false
  const type = computed(() => route.params.type as ResourceType)
  const session = computed(() => browse.ensure(type.value))
  const tree = computed(() => categoryStore.treeFor(type.value))
  const emptyHint = computed(
    () => profileFor(type.value)?.emptyHint ?? t('noResourcesYet' /* i18n: 暂无资源 */),
  )
  const featureNav = computed(() => {
    const nav = capabilityFor(type.value)?.nav ?? []
    const entries: Record<TypeNavKey, { label: string; route: string }> = {
      characters: { label: t('characters' /* i18n: 角色 */), route: 'TypeCharacters' },
      persons: { label: t('actors' /* i18n: 扮演者 */), route: 'TypePersons' },
      timeline: { label: t('timeline' /* i18n: 时间线 */), route: 'TypeTimelines' },
      map: { label: t('map' /* i18n: 地图 */), route: 'TypeMaps' },
    }
    return nav.map((key) => ({ key, ...entries[key] }))
  })
  function parseIds(raw: unknown): number[] {
    if (Array.isArray(raw)) return raw.flatMap((item) => parseIds(item))
    if (typeof raw !== 'string' || !raw.trim()) return []
    return raw
      .split(',')
      .map((item) => Number(item))
      .filter((item) => Number.isFinite(item) && item > 0)
  }
  function applyQuery(): void {
    const profile = profileFor(type.value)
    if (!profile || sectionVisibility.isPathHidden(profile.routePath)) {
      void router.replace('/')
      return
    }
    const query = route.query
    hydrating = true
    browse.patch(type.value, undefined, {
      categoryIds: parseIds(query.categoryIds ?? query.categoryId),
      uncategorized: query.uncategorized === '1',
      tagIds: parseIds(query.tagIds),
      sort: typeof query.sort === 'string' ? query.sort : session.value.sort,
      order: query.order === 'asc' ? 'asc' : 'desc',
      savedViewId: null,
    })
    const focus = Number(query.focus)
    if (Number.isFinite(focus) && focus > 0) {
      selection.select(focus)
    }
    hydrating = false
  }
  async function loadTree(): Promise<void> {
    try {
      await categoryStore.load(type.value)
    } catch (error) {
      notify.fromError(error, {
        context: t('loadCategoryTree' /* i18n: 读取分类树 */),
      })
    }
  }
  function openManage(): void {
    manageParentId.value = null
    manageOpen.value = true
  }
  function openCreateChild(id: number): void {
    manageParentId.value = id
    manageOpen.value = true
  }
  function selectCategory(ids: number[], uncategorized: boolean): void {
    browse.patch(type.value, undefined, {
      categoryIds: ids,
      uncategorized,
      savedViewId: null,
    })
  }
  function syncQuery(): void {
    if (hydrating || route.name !== 'Library') return
    const current = session.value
    const query: Record<string, string> = {}
    if (current.categoryIds.length) query.categoryIds = current.categoryIds.join(',')
    if (current.uncategorized) query.uncategorized = '1'
    if (current.tagIds.length) query.tagIds = current.tagIds.join(',')
    if (current.q.trim()) query.q = current.q.trim()
    if (current.sort !== 'createdAt') query.sort = current.sort
    if (current.order !== 'desc') query.order = current.order
    const next = new URLSearchParams(query).toString()
    const path = next ? `/library/${type.value}?${next}` : `/library/${type.value}`
    if (route.fullPath.replace(/^#/, '') !== path) void router.replace(path)
  }
  watch(
    () => route.params.type,
    async () => {
      if (route.name !== 'Library') return
      applyQuery()
      await loadTree()
    },
  )
  watch(
    () => library.categoryRevision(type.value),
    () => {
      if (route.name === 'Library') void categoryStore.load(type.value, true)
    },
  )
  watch(
    () => privacy.unlocked,
    async () => {
      categoryStore.invalidate()
      library.invalidate({ resources: true, categories: true, home: true })
      if (route.name === 'Library') await loadTree()
    },
  )
  watch(session, syncQuery, {
    deep: true,
  })
  onMounted(async () => {
    applyQuery()
    await loadTree()
  })

  return {
    type,
    session,
    tree,
    emptyHint,
    featureNav,
    manageOpen,
    manageParentId,
    openManage,
    openCreateChild,
    selectCategory,
  }
}
