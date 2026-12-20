/**
 * 合集详情页：成员网格、筛选、排序、重命名与导出。
 *
 * 页面只保留模板渲染；HTTP、消费打开、选中 store 与库版本刷新都收在这里。
 */
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { notify } from '@/application/notify'
import { getCategoryTree, getTags, resolveCardImageUrl } from '@/infrastructure/http'
import { openResource } from '@/application/consume/consumeResource'
import {
  cancelCollectionExport,
  collectionExportProgress,
  collectionMembers,
  deleteCollection as deleteCollectionApi,
  exportCollection,
  getCollection,
  moveCollectionItem,
  patchCollection,
  removeCollectionItem,
} from '@/infrastructure/http/collections'
import type {
  CollectionExportProgress,
  CollectionExportResult,
} from '@/infrastructure/http/collections'
import type { CategoryNode, Collection, Resource, ResourceType } from '@/domain'
import { RESOURCE_TYPE_LABEL, flattenCategoryTree } from '@/domain'
import { resolveSelectionIntent } from '@/domain'
import { collectionComics } from '@/domain/comicCollection'
import { useSelectionStore } from '@/application/stores/selection'
import { useLibraryStore } from '@/application/stores/library'
import { t } from '@/i18n'

export function useCollectionDetail() {
  const route = useRoute()
  const router = useRouter()
  const selection = useSelectionStore()
  const library = useLibraryStore()
  const collection = ref<Collection | null>(null)
  const members = ref<Resource[]>([])
  const loading = ref(false)
  const loadError = ref<string | null>(null)
  const renameOpen = ref(false)
  const renameTitle = ref('')
  const renameDescription = ref('')
  const renaming = ref(false)
  const selectedId = computed(() => selection.selectedId)
  const activeType = ref<ResourceType | 'all'>('all')
  const categoryId = ref<number | null>(null)
  const tagIds = ref<number[]>([])
  const categoryTree = ref<CategoryNode[]>([])
  const tagOptions = ref<
    {
      label: string
      value: number
    }[]
  >([])
  const types = computed(() => [...new Set(members.value.map((item) => item.type))])
  const comicEntries = computed(() => collectionComics(members.value))
  const typeTabs = computed(() => [
    {
      label: t('all' /* i18n: 全部 */),
      value: 'all' as const,
    },
    ...types.value.map((type) => ({
      label: RESOURCE_TYPE_LABEL[type] ?? type,
      value: type,
    })),
  ])
  const categoryOptions = computed(() =>
    flattenCategoryTree(categoryTree.value).map((category) => ({
      label: category.name,
      value: category.id,
    })),
  )
  const categoryFilterIds = computed(() => {
    if (categoryId.value === null) return null
    const byId = new Map(flattenCategoryTree(categoryTree.value).map((node) => [node.id, node]))
    const ids = new Set<number>()
    const walk = (id: number): void => {
      if (ids.has(id)) return
      ids.add(id)
      for (const node of byId.values()) {
        if (node.parentId === id) walk(node.id)
      }
    }
    walk(categoryId.value)
    return ids
  })
  const filteredMembers = computed(() =>
    members.value.filter((item) => {
      if (activeType.value !== 'all' && item.type !== activeType.value) return false
      if (
        categoryFilterIds.value !== null &&
        !(item.categories ?? []).some(
          (category) => category.id !== undefined && categoryFilterIds.value?.has(category.id),
        )
      ) {
        return false
      }
      if (tagIds.value.length > 0) {
        const ids = new Set(
          (item.tags ?? []).flatMap((tag) => (tag.id === undefined ? [] : [tag.id])),
        )
        if (!tagIds.value.every((id) => ids.has(id))) return false
      }
      return true
    }),
  )
  const gridItems = computed(() =>
    filteredMembers.value.flatMap((item) =>
      item.id === undefined
        ? []
        : [
            {
              id: item.id,
              title: item.title,
              coverUrl: resolveCardImageUrl(item),
            },
          ],
    ),
  )
  async function load(): Promise<void> {
    const id = Number(route.params.id)
    if (!Number.isFinite(id)) return
    loading.value = true
    loadError.value = null
    try {
      collection.value = await getCollection(id)
      members.value = await collectionMembers(id)
      if (types.value.length === 1) activeType.value = types.value[0]
      loading.value = false
    } catch (error) {
      loading.value = false
      loadError.value = t('failedToLoad' /* i18n: 加载失败 */)
      notify.fromError(error, {
        context: t('loadCollections' /* i18n: 读取合集 */),
      })
    }
  }
  function playlistFor(type: ResourceType): number[] {
    return filteredMembers.value.flatMap((item) =>
      item.id !== undefined && item.type === type ? [item.id] : [],
    )
  }
  function onCardClick(_event: MouseEvent, itemId: number): void {
    const item = members.value.find((row) => row.id === itemId)
    if (!item) return
    if (selection.selectedId === itemId) {
      void openResource(item, {
        playlist: playlistFor(item.type),
      })
      return
    }
    selection.select(itemId)
  }
  /**
   * 键盘 Enter/Space（VirtualGrid 的 card-open）：无修饰键直接打开、不要求先选中；
   * Shift / Ctrl-Cmd 与鼠标点击一致地只做选中（集合内是单选，不打开）。
   */
  function onCardOpen(itemId: number | undefined, event?: KeyboardEvent): void {
    if (itemId === undefined) return
    const item = members.value.find((row) => row.id === itemId)
    if (!item) return
    if (resolveSelectionIntent(event) !== 'open') {
      selection.select(itemId)
      return
    }
    void openResource(item, {
      playlist: playlistFor(item.type),
    })
  }
  async function removeSelected(): Promise<void> {
    const id = Number(route.params.id)
    const rid = selectedId.value
    if (!Number.isFinite(id) || rid === null) return
    try {
      await removeCollectionItem(id, rid)
      selection.clear()
      library.invalidate({
        collections: true,
        resources: true,
        home: true,
      })
    } catch (error) {
      notify.fromError(error, {
        context: t('removeFromCollection' /* i18n: 移出合集 */),
      })
    }
  }
  async function moveSelected(direction: 'up' | 'down'): Promise<void> {
    const id = Number(route.params.id)
    const rid = selectedId.value
    if (!Number.isFinite(id) || rid === null) return
    try {
      await moveCollectionItem(id, rid, direction)
      library.invalidate({
        collections: true,
        home: true,
      })
    } catch (error) {
      notify.fromError(error, {
        context: t('reorder' /* i18n: 调整顺序 */),
      })
    }
  }
  async function removeCollection(): Promise<void> {
    const id = Number(route.params.id)
    if (!Number.isFinite(id)) return
    try {
      await deleteCollectionApi(id)
      library.invalidate({
        collections: true,
        resources: true,
        home: true,
      })
      notify.toast.success(t('collectionDeleted' /* i18n: 已删除合集 */))
      void router.push('/collections')
    } catch (error) {
      notify.fromError(error, {
        context: t('deleteCollection' /* i18n: 删除合集 */),
      })
    }
  }
  function openRename(): void {
    renameTitle.value = collection.value?.title ?? ''
    renameDescription.value = collection.value?.description ?? ''
    renameOpen.value = true
  }
  async function submitRename(): Promise<void> {
    const id = Number(route.params.id)
    const title = renameTitle.value.trim()
    if (!Number.isFinite(id) || !title) return
    const description = renameDescription.value.trim()
    renaming.value = true
    try {
      const updated = await patchCollection(id, { title, description })
      if (collection.value) {
        collection.value.title = updated.title
        collection.value.description = updated.description
      }
      renameOpen.value = false
      library.invalidate({ collections: true, home: true })
      notify.toast.success(
        t('name1Saved' /* i18n: {name1}已保存 */, { name1: t('collections' /* i18n: 合集 */) }),
      )
    } catch (error) {
      notify.fromError(error, {
        context: t('failedToSaveCollection' /* i18n: 保存合集失败 */),
      })
    } finally {
      renaming.value = false
    }
  }
  function goBack(): void {
    void router.push('/collections')
  }
  function readComicsSequentially(): void {
    const id = Number(route.params.id)
    const first = comicEntries.value[0]
    if (!Number.isFinite(id) || !first) return
    void router.push({
      name: 'ComicReader',
      params: { id: first.id },
      query: { collection: String(id) },
    })
  }
  const exporting = ref(false)
  const exportProgress = ref<CollectionExportProgress | null>(null)
  let progressTimer: ReturnType<typeof setInterval> | null = null
  function stopProgressPolling(): void {
    if (progressTimer !== null) {
      clearInterval(progressTimer)
      progressTimer = null
    }
  }

  /** 导出在单个请求里跑，进度只能轮询后端；查询失败不打断导出本身。 */
  function startProgressPolling(id: number): void {
    stopProgressPolling()
    const tick = async (): Promise<void> => {
      try {
        exportProgress.value = await collectionExportProgress(id)
      } catch {
        // 下一跳再试
      }
    }
    void tick()
    progressTimer = setInterval(() => void tick(), 500)
  }

  function notifyExportResult(result: CollectionExportResult): void {
    if (result.cancelled) {
      notify.toast.warning(
        t('exportCancelledCleanedName1Files' /* i18n: 已取消导出，清理 {name1} 个文件 */, {
          name1: result.cleaned,
        }),
      )
      return
    }
    if (result.failed > 0) {
      notify.toast.warning(
        t('exportedName1FilesFailedName2' /* i18n: 已导出 {name1} 个文件，{name2} 个失败 */, {
          name1: result.exported,
          name2: result.failed,
        }),
      )
      return
    }
    if (result.skipped > 0) {
      notify.toast.warning(
        t(
          'exportedName1FilesSkippedName2File' /* i18n: 已导出 {name1} 个文件，跳过 {name2} 个（文件缺失） */,
          {
            name1: result.exported,
            name2: result.skipped,
          },
        ),
      )
      return
    }
    if (result.existing > 0) {
      notify.toast.success(
        t(
          'exportedName1FilesName2AlreadyExisted' /* i18n: 已导出 {name1} 个文件，{name2} 个已存在跳过 */,
          { name1: result.exported, name2: result.existing },
        ),
      )
      return
    }
    notify.toast.success(
      t('exportedName1Files' /* i18n: 已导出 {name1} 个文件 */, {
        name1: result.exported,
      }),
    )
  }

  async function exportToFolder(): Promise<void> {
    const id = Number(route.params.id)
    if (!Number.isFinite(id)) return
    const dir = await window.electron?.selectDirectory()
    if (!dir) return
    exporting.value = true
    startProgressPolling(id)
    try {
      const result = await exportCollection(id, dir)
      notifyExportResult(result)
    } catch (error) {
      notify.fromError(error, {
        context: t('exportCollection' /* i18n: 导出合集 */),
      })
    } finally {
      stopProgressPolling()
      exporting.value = false
      exportProgress.value = null
    }
  }

  async function cancelExport(): Promise<void> {
    const id = Number(route.params.id)
    if (!Number.isFinite(id)) return
    try {
      exportProgress.value = await cancelCollectionExport(id)
    } catch (error) {
      notify.fromError(error, {
        context: t('cancelExport' /* i18n: 取消导出 */),
      })
    }
  }
  async function loadCategories(): Promise<void> {
    categoryId.value = null
    if (activeType.value === 'all') {
      categoryTree.value = []
      return
    }
    try {
      categoryTree.value = await getCategoryTree(activeType.value)
    } catch (error) {
      notify.fromError(error, {
        context: t('loadCategories' /* i18n: 读取分类 */),
      })
    }
  }
  onUnmounted(() => {
    stopProgressPolling()
  })

  onMounted(() => {
    selection.clear()
    void load()
    void getTags().then((tags) => {
      tagOptions.value = tags.flatMap((tag) =>
        tag.id === undefined
          ? []
          : [
              {
                label: tag.name,
                value: tag.id,
              },
            ],
      )
    })
  })
  watch(activeType, () => {
    void loadCategories()
    selection.clear()
  })
  watch([categoryId, tagIds], () => {
    selection.clear()
  })
  watch(
    () => [
      library.categoryRevision(activeType.value === 'all' ? undefined : activeType.value),
      library.tagsRevision,
    ],
    () => {
      void loadCategories()
      void getTags().then((tags) => {
        tagOptions.value = tags.flatMap((tag) =>
          tag.id === undefined
            ? []
            : [
                {
                  label: tag.name,
                  value: tag.id,
                },
              ],
        )
      })
    },
  )
  watch(
    () => [library.collectionsRevision, library.resourceRevision()],
    () => {
      if (Number.isFinite(Number(route.params.id))) void load()
    },
  )

  return {
    collection,
    members,
    loading,
    loadError,
    load,
    renameOpen,
    renameTitle,
    renameDescription,
    renaming,
    selectedId,
    activeType,
    categoryId,
    tagIds,
    categoryOptions,
    tagOptions,
    types,
    comicEntries,
    typeTabs,
    filteredMembers,
    gridItems,
    exporting,
    exportProgress,
    openRename,
    moveSelected,
    removeSelected,
    removeCollection,
    exportToFolder,
    cancelExport,
    goBack,
    readComicsSequentially,
    onCardClick,
    onCardOpen,
    submitRename,
  }
}
