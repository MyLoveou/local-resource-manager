/**
 * 信息栏的元数据草稿：快照对比、保存、编辑弹窗与封面。
 *
 * 从 InfoPanel 抽出：草稿只围绕当前选中资源，保存后要回写 resource 并失效
 * 列表缓存，集中在这里避免主组件继续膨胀。
 */
import { computed, onScopeDispose, reactive, ref, watch, type Ref } from 'vue'
import { useLibraryStore } from '@/application/stores/library'
import { useResourceEditIntentStore } from '@/application/stores/resourceIntent'
import { useSelectionStore } from '@/application/stores/selection'
import { resolveCardImageUrl } from '@/infrastructure/http'
import { useResourceHandle } from '@/hooks/useResourceHandle'
import { t } from '@/i18n'
import {
  COVER_FILE_FILTER,
  FILE_ROLE,
  consumeKindOf,
  localInputToTakenAt,
  magnetsFromExtra,
  normalizeMagnetLines,
  profileFor,
  takenAtToLocalInput,
} from '@/domain'
import type { CategoryNode, MetadataDraft, Resource } from '@/domain'
import type { CaptureInfoPanelSelection } from './useInfoPanelSelection'

export function useInfoPanelDraft(deps: {
  captureSelection: CaptureInfoPanelSelection
  resource: Ref<Resource | null>
  errorMessage: Ref<string>
  categories: Ref<CategoryNode[]>
}) {
  const library = useLibraryStore()
  const selection = useSelectionStore()
  const editIntent = useResourceEditIntentStore()
  const { patchResource, replaceCover } = useResourceHandle()
  const saving = ref(false)
  const editOpen = ref(false)
  const modalTextSnapshot = ref<{
    title: string
    description: string
    synopsis: string
  } | null>(null)
  const draft = reactive<MetadataDraft>({
    title: '',
    description: '',
    synopsis: '',
    author: '',
    ratingStars: 0,
    categoryIds: [],
    tagNames: [],
    tagInput: '',
    pendingCoverPath: null,
    takenAtLocal: '',
    magnetsText: '',
  })

  function applyResourceToDraft(row: Resource): void {
    draft.title = row.title
    draft.description = row.description ?? ''
    draft.synopsis = row.synopsis ?? ''
    draft.author = row.author ?? ''
    draft.ratingStars = (row.rating ?? 0) / 2
    draft.magnetsText = row.type === 'av' ? magnetsFromExtra(row.extra).join('\n') : ''
    draft.categoryIds = (row.categories ?? [])
      .map((category) => category.id)
      .filter((id): id is number => id != null)
    draft.tagNames = (row.tags ?? []).map((t) => t.name)
    draft.tagInput = ''
    draft.pendingCoverPath = null
    const primary = row.files?.find((f) => f.role === FILE_ROLE.PRIMARY) ?? row.files?.[0]
    draft.takenAtLocal = takenAtToLocalInput(primary?.exifTakenAt)
  }

  function primaryTakenAt(row: Resource): string | null | undefined {
    const files = row.files ?? []
    return (files.find((f) => f.role === FILE_ROLE.PRIMARY) ?? files[0])?.exifTakenAt
  }

  function snapshotEqualsSaved(): boolean {
    const row = deps.resource.value
    if (!row) return true
    const savedTags = (row.tags ?? []).map((t) => t.name).join('\0')
    const draftTags = [...draft.tagNames].join('\0')
    const savedCategories = (row.categories ?? [])
      .map((category) => category.id ?? 0)
      .sort()
      .join(',')
    const draftCategories = [...draft.categoryIds].sort().join(',')
    return (
      draft.ratingStars === (row.rating ?? 0) / 2 &&
      (draft.description ?? '') === (row.description ?? '') &&
      (draft.synopsis ?? '') === (row.synopsis ?? '') &&
      (draft.author ?? '') === (row.author ?? '') &&
      savedCategories === draftCategories &&
      savedTags === draftTags &&
      (row.type !== 'av' ||
        magnetsFromExtra(row.extra).join('\0') ===
          normalizeMagnetLines(draft.magnetsText).join('\0')) &&
      draft.tagInput.trim() === '' &&
      draft.takenAtLocal === takenAtToLocalInput(primaryTakenAt(row))
    )
  }

  const dirty = computed(() => !!deps.captureSelection() && !snapshotEqualsSaved())

  // UNVERIFIED: 换封面/手选封面的 Electron 手验（收尾清单 library-covers 2.5）尚未执行。
  /** 图片主文件即作品，不能换封面；其余类型可手选海报。 */
  const canChangeCover = computed(
    () =>
      !!deps.captureSelection() &&
      deps.resource.value != null &&
      profileFor(deps.resource.value.type)?.allowsUserCover === true,
  )

  const modalCoverUrl = computed(() => resolveCardImageUrl(deps.resource.value ?? {}))

  function onTakenAtInput(event: Event): void {
    draft.takenAtLocal = (event.target as HTMLInputElement).value
  }

  function commitTagInput(): void {
    const text = draft.tagInput.trim()
    if (!text) return
    if (!draft.tagNames.includes(text)) {
      draft.tagNames.push(text)
    }
    draft.tagInput = ''
  }

  function removeTag(name: string): void {
    draft.tagNames = draft.tagNames.filter((item) => item !== name)
  }

  function flushTagInput(): void {
    if (draft.tagInput.trim()) commitTagInput()
  }

  async function persist(
    includeTextFields: boolean,
    target = deps.captureSelection(),
  ): Promise<boolean> {
    if (!target?.isCurrent() || saving.value) return false
    const { id, resource: row } = target
    flushTagInput()
    const previousCategoryIds = (row.categories ?? [])
      .map((category) => category.id ?? 0)
      .sort()
      .join(',')
    const nextCategoryIds = [...draft.categoryIds].sort().join(',')
    saving.value = true
    deps.errorMessage.value = ''
    let patched
    try {
      patched = await patchResource(id, {
        ...(includeTextFields
          ? {
              title: draft.title,
            }
          : {}),
        description: draft.description || null,
        synopsis: draft.synopsis || null,
        author: draft.author || null,
        rating: draft.ratingStars * 2,
        categoryIds: [...draft.categoryIds],
        tagNames: [...draft.tagNames],
        ...(consumeKindOf(row.type) === 'overlay-image'
          ? {
              exifTakenAt: localInputToTakenAt(draft.takenAtLocal),
            }
          : {}),
        ...(row.type === 'av' ? { magnets: normalizeMagnetLines(draft.magnetsText) } : {}),
      })
    } catch (error) {
      if (target.isCurrent()) deps.errorMessage.value = t('saveFailed' /* i18n: 保存失败 */)
      console.error(error)
      saving.value = false
      return false
    }
    try {
      if (target.isCurrent()) {
        deps.resource.value = patched
        const pending = draft.pendingCoverPath
        applyResourceToDraft(patched)
        draft.pendingCoverPath = pending
      }
      library.patchResourceRow(patched)
      library.invalidate({
        // 分类变化会影响当前筛选（如未分类/某分类节点）与分类计数；仅原地
        // 替换行会让已不属于当前筛选的资源继续留在列表里，必须重取列表。
        ...(previousCategoryIds !== nextCategoryIds ? { resources: [patched.type] } : {}),
        categories: [patched.type],
        tags: true,
        home: true,
      })
      return true
    } catch (error) {
      // 服务端已保存成功；本地列表同步失败不应再报「保存失败」。
      console.warn('保存成功，但本地列表同步失败', error)
      return true
    } finally {
      saving.value = false
    }
  }

  async function savePanel(): Promise<void> {
    await persist(false)
  }

  const categoryOptions = computed(() => {
    const out: {
      label: string
      value: number
    }[] = []
    const walk = (nodes: CategoryNode[], prefix = ''): void => {
      for (const node of nodes) {
        const path = prefix ? `${prefix} / ${node.name}` : node.name
        out.push({
          label: path,
          value: node.id,
        })
        if (node.children?.length) walk(node.children, path)
      }
    }
    walk(deps.categories.value)
    return out
  })

  function openModal(): void {
    if (!deps.captureSelection()) return
    modalTextSnapshot.value = {
      title: draft.title,
      description: draft.description,
      synopsis: draft.synopsis,
    }
    draft.pendingCoverPath = null
    editOpen.value = true
  }

  // 卡片右键「编辑」只登记意图；这里等资源与草稿加载完再打开同一个编辑弹窗。
  // 加载途中改选别的资源时作废请求，避免之后切回旧资源突然弹窗。
  watch(
    () =>
      [selection.selectedId, deps.resource.value?.id ?? null, editIntent.pendingEditId] as const,
    ([selectedId, loadedId, requestedId]) => {
      if (requestedId == null) return
      if (selectedId !== requestedId) {
        editIntent.clearEdit(requestedId)
        return
      }
      if (loadedId !== requestedId) return
      openModal()
      editIntent.clearEdit(requestedId)
    },
  )
  onScopeDispose(() => {
    const pending = editIntent.pendingEditId
    if (pending != null) editIntent.clearEdit(pending)
  })

  async function saveModal(): Promise<void> {
    const target = deps.captureSelection()
    if (!target) return
    const pending = draft.pendingCoverPath
    const ok = await persist(true, target)
    if (!ok || !target.isCurrent()) return
    modalTextSnapshot.value = null
    if (pending) {
      try {
        const updated = await replaceCover(target.id, pending)
        if (target.isCurrent()) {
          deps.resource.value = updated
          applyResourceToDraft(updated)
        }
        library.patchResourceRow(updated)
        library.invalidate({
          home: true,
        })
      } catch (error) {
        if (target.isCurrent()) {
          deps.errorMessage.value = t('failedToChangeCover' /* i18n: 更换封面失败 */)
          draft.pendingCoverPath = pending
        }
        console.error(error)
        return
      }
    }
    if (target.isCurrent()) editOpen.value = false
  }

  function cancelModal(): void {
    if (modalTextSnapshot.value) {
      draft.title = modalTextSnapshot.value.title
      draft.description = modalTextSnapshot.value.description
      draft.synopsis = modalTextSnapshot.value.synopsis
    }
    modalTextSnapshot.value = null
    draft.pendingCoverPath = null
    editOpen.value = false
  }

  function onModalShow(value: boolean): void {
    if (!value) cancelModal()
    else editOpen.value = true
  }

  async function pickCoverImmediate(): Promise<void> {
    const target = deps.captureSelection()
    if (!target || !canChangeCover.value) return
    const paths = (await window.electron.selectFiles([COVER_FILE_FILTER])) ?? []
    const path = paths[0]
    if (!path || !target.isCurrent()) return
    deps.errorMessage.value = ''
    try {
      const updated = await replaceCover(target.id, path)
      if (target.isCurrent()) {
        deps.resource.value = updated
        applyResourceToDraft(updated)
      }
      library.invalidate({
        resources: [updated.type],
        home: true,
      })
    } catch (error) {
      if (target.isCurrent())
        deps.errorMessage.value = t('failedToChangeCover' /* i18n: 更换封面失败 */)
      console.error(error)
    }
  }

  async function pickCoverForModal(): Promise<void> {
    const target = deps.captureSelection()
    if (!target || !canChangeCover.value) return
    const paths = (await window.electron.selectFiles([COVER_FILE_FILTER])) ?? []
    const path = paths[0]
    if (path && target.isCurrent() && editOpen.value) draft.pendingCoverPath = path
  }

  return {
    draft,
    dirty,
    saving,
    editOpen,
    canChangeCover,
    modalCoverUrl,
    categoryOptions,
    applyResourceToDraft,
    onTakenAtInput,
    commitTagInput,
    removeTag,
    savePanel,
    openModal,
    saveModal,
    cancelModal,
    onModalShow,
    pickCoverImmediate,
    pickCoverForModal,
  }
}
