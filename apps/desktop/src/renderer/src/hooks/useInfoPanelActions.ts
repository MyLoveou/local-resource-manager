/**
 * 信息栏的操作：刮削、字幕、时间线/地图开关、系统打开与删除。
 *
 * 从 InfoPanel 抽出：这些都改写当前资源或调用系统能力，主组件只负责接线。
 */
import { computed, ref, type ComputedRef, type Ref } from 'vue'
import { notify } from '@/application/notify'
import { useImageViewerStore } from '@/application/stores/imageViewer'
import { useLibraryStore } from '@/application/stores/library'
import { useSelectionStore } from '@/application/stores/selection'
import { useVideoPlayerStore } from '@/application/stores/videoPlayer'
import { useResourceHandle } from '@/hooks/useResourceHandle'
import { openResource } from '@/infrastructure/consume/consumeResource'
import {
  getResource,
  invalidateResourceCache,
  parseAvResource,
  rebuildThumbnail,
} from '@/infrastructure/http'
import {
  launchOrPrimaryPath,
  openAny,
  openLaunchOrPrimary,
  openPrimaryWithOther,
  revealInFolder,
  revealablePath,
} from '@/infrastructure/shell/openLibraryFile'
import { t } from '@/i18n'
import {
  FILE_ROLE,
  SUBTITLE_FILE_FILTER,
  canScrapeResourceType,
  consumeKindOf,
  scrapeQueryEmptyHint as queryEmptyHintFor,
  scrapeQueryPlaceholder as queryPlaceholderFor,
  scrapeUnavailableLabel,
} from '@/domain'
import type { DropdownOption } from 'naive-ui'
import type { Resource } from '@/domain'
import { photoViewScopeFor } from '@/domain/capabilities'
import type { CaptureInfoPanelSelection } from './useInfoPanelSelection'

export function useInfoPanelActions(deps: {
  captureSelection: CaptureInfoPanelSelection
  resource: Ref<Resource | null>
  errorMessage: Ref<string>
  applyResourceToDraft: (row: Resource) => void
  canChangeCover: ComputedRef<boolean>
  pickCoverImmediate: () => Promise<void>
}) {
  const library = useLibraryStore()
  const selection = useSelectionStore()
  const imageViewer = useImageViewerStore()
  const videoPlayer = useVideoPlayerStore()
  const { deleteResource, restoreResource, purgeResource, patchResource, addSubtitle } =
    useResourceHandle()

  const shellBusy = ref(false)
  const subtitleBusy = ref(false)
  const timelineBusy = ref(false)
  const mapBusy = ref(false)
  const deleting = ref(false)
  const thumbnailBusy = ref(false)
  const collectionOpen = ref(false)

  const consume = computed(() =>
    deps.resource.value ? consumeKindOf(deps.resource.value.type) : undefined,
  )
  const isVideo = computed(() => consume.value === 'overlay-video')
  const isImage = computed(() => consume.value === 'overlay-image')
  const isShellOpen = computed(() => consume.value === 'shell-open')
  const isWork = computed(() => deps.resource.value?.type === 'work_directory')
  const hasLaunch = computed(() =>
    (deps.resource.value?.files ?? []).some((f) => f.role === FILE_ROLE.LAUNCH),
  )
  const canShellOpen = computed(() => launchOrPrimaryPath(deps.resource.value) != null)
  const canReveal = computed(() => revealablePath(deps.resource.value) != null)
  const shellActionLabel = computed(() => {
    if (isWork.value) return t('openExternally' /* i18n: 外部打开 */)
    return hasLaunch.value ? t('launch' /* i18n: 启动 */) : t('open' /* i18n: 打开 */)
  })
  const revealLabel = computed(() =>
    isWork.value
      ? t('fileExplorer' /* i18n: 资源管理器 */)
      : t('openFileLocation' /* i18n: 打开所在位置 */),
  )
  const wantsScrapeQuery = computed(() => canScrapeResourceType(deps.resource.value?.type))
  const scrapeQueryPlaceholder = computed(() => queryPlaceholderFor(deps.resource.value?.type))
  const scrapeQueryEmptyHint = computed(() => queryEmptyHintFor(deps.resource.value?.type))

  const scrapeBusy = ref(false)
  const avBusy = ref(false)
  const scrapeOpen = ref(false)
  const scrapeIds = ref<number[]>([])
  const scrapeForce = ref(false)
  const scrapePreferLatest = ref(false)
  const scrapeQuery = ref('')
  const scrapeQueryHint = ref('')
  let scrapeTarget: ReturnType<CaptureInfoPanelSelection>

  function openScrape(force: boolean): void {
    const target = deps.captureSelection()
    if (!target || !wantsScrapeQuery.value) return
    scrapeTarget = target
    const typed = scrapeQuery.value.trim()
    deps.errorMessage.value = ''
    scrapeQueryHint.value = typed
    scrapeForce.value = force || typed.length > 0
    scrapePreferLatest.value = !scrapeForce.value && deps.resource.value?.scrapePending === true
    scrapeIds.value = [target.id]
    scrapeOpen.value = true
  }

  async function onScrapeApplied(): Promise<void> {
    const target = scrapeTarget
    if (!target?.isCurrent()) return
    invalidateResourceCache(target.id)
    const row = await getResource(target.id)
    if (target.isCurrent()) {
      deps.resource.value = row
      deps.applyResourceToDraft(row)
    }
  }

  const moreOptions = computed((): DropdownOption[] => {
    const items: DropdownOption[] = []
    if (deps.canChangeCover.value)
      items.push({
        label: t('changeCover' /* i18n: 更换封面 */),
        key: 'cover',
      })
    if (wantsScrapeQuery.value) {
      items.push({
        label: deps.resource.value?.scrapePending
          ? t('viewCandidates' /* i18n: 查看候选 */)
          : t('fetchMetadata' /* i18n: 获取元数据 */),
        key: 'scrape',
        disabled: scrapeBusy.value,
      })
      if (deps.resource.value?.scrapePending) {
        items.push({
          label: t('searchMetadataAgain' /* i18n: 重新搜索元数据 */),
          key: 'scrapeForce',
          disabled: scrapeBusy.value,
        })
      }
    }
    const unavailableLabel = scrapeUnavailableLabel(deps.resource.value?.type)
    if (unavailableLabel) {
      items.push({
        label: unavailableLabel,
        key: 'scrape-unavailable',
        disabled: true,
      })
    }
    items.push({
      label: t('addToCollection' /* i18n: 加入合集 */),
      key: 'collections',
    })
    if (isVideo.value)
      items.push({
        label: t('addSubtitle' /* i18n: 添加字幕 */),
        key: 'subtitle',
        disabled: subtitleBusy.value,
      })
    if (isImage.value || isShellOpen.value || consume.value === 'overlay-model') {
      items.push({
        label: t('openWithDefaultApp' /* i18n: 打开默认应用 */),
        key: 'openDefault',
        disabled: shellBusy.value,
      })
      if (!isWork.value) {
        items.push({
          label: t('openWithAnotherApp' /* i18n: 用其他应用打开 */),
          key: 'openWith',
          disabled: shellBusy.value,
        })
      }
    }
    if (canReveal.value) {
      items.push({
        label: revealLabel.value,
        key: 'reveal',
        disabled: shellBusy.value,
      })
    }
    return items
  })

  async function rebuildCurrentThumbnail(): Promise<void> {
    const target = deps.captureSelection()
    if (!target || !isImage.value) return
    const { id } = target
    thumbnailBusy.value = true
    try {
      const result = await rebuildThumbnail(id)
      invalidateResourceCache(id)
      const row = await getResource(id)
      if (target.isCurrent()) deps.resource.value = row
      if (result.failed)
        notify.toast.error(t('failedToRebuildThumbnail' /* i18n: 缩略图重建失败 */))
      else if (result.skipped)
        notify.toast.warning(t('noSourceImageAvailable' /* i18n: 没有可用的源图 */))
      else notify.toast.success(t('thumbnailRebuilt' /* i18n: 缩略图已重建 */))
    } catch (error) {
      notify.fromError(error, {
        context: t('rebuildThumbnails' /* i18n: 重建缩略图 */),
      })
    } finally {
      thumbnailBusy.value = false
    }
  }

  async function toggleTimeline(checked: boolean): Promise<void> {
    const target = deps.captureSelection()
    if (!target || !photoViewScopeFor(target.resource.type)) return
    timelineBusy.value = true
    try {
      const patched = await patchResource(target.id, {
        timelineVisible: checked,
      })
      if (target.isCurrent()) deps.resource.value = patched
      library.invalidate({
        resources: [patched.type],
        home: true,
      })
    } catch (error) {
      notify.fromError(error, {
        context: t('failedToUpdateMapStatus' /* i18n: 更新地图状态失败 */),
      })
    } finally {
      timelineBusy.value = false
    }
  }

  async function toggleMap(checked: boolean): Promise<void> {
    const target = deps.captureSelection()
    if (!target || !photoViewScopeFor(target.resource.type)) return
    mapBusy.value = true
    try {
      const patched = await patchResource(target.id, {
        mapVisible: checked,
      })
      if (target.isCurrent()) deps.resource.value = patched
      library.invalidate({
        resources: [patched.type],
        savedViews: true,
        home: true,
      })
    } catch (error) {
      notify.fromError(error, {
        context: t('failedToUpdateMapStatus' /* i18n: 更新地图状态失败 */),
      })
    } finally {
      mapBusy.value = false
    }
  }

  async function pickSubtitle(): Promise<void> {
    const target = deps.captureSelection()
    if (!target || !isVideo.value) return
    const paths = (await window.electron.selectFiles([SUBTITLE_FILE_FILTER])) ?? []
    const path = paths[0]
    if (!path || !target.isCurrent()) return
    subtitleBusy.value = true
    deps.errorMessage.value = ''
    try {
      const updated = await addSubtitle(target.id, path)
      if (target.isCurrent()) deps.resource.value = updated
    } catch (error) {
      if (target.isCurrent())
        deps.errorMessage.value = t('failedToAddSubtitle' /* i18n: 添加字幕失败 */)
      console.error(error)
    } finally {
      subtitleBusy.value = false
    }
  }

  function openViewerFromCover(): void {
    const target = deps.captureSelection()
    if (!target || !isImage.value) return
    const { id, resource: row } = target
    const bound = imageViewer.boundImageIds()
    const ids = bound.includes(id) ? bound : [id]
    void openResource(row, { playlist: ids })
  }

  async function recognizeAvMetadata(): Promise<void> {
    const target = deps.captureSelection()
    if (!target || target.resource.type !== 'av') return
    avBusy.value = true
    deps.errorMessage.value = ''
    try {
      await parseAvResource(target.id)
      if (!target.isCurrent()) return
      await reloadResource()
      notify.toast.success(t('avMetadataApplied' /* i18n: 已识别番号并补齐元数据 */))
    } catch (error) {
      if (target.isCurrent())
        deps.errorMessage.value = t('avMetadataFailed' /* i18n: 未识别出番号，可手动编辑标题 */)
      console.error(error)
    } finally {
      avBusy.value = false
    }
  }

  async function reloadResource(): Promise<void> {
    const target = deps.captureSelection()
    if (!target) return
    const row = await getResource(target.id)
    if (target.isCurrent()) deps.resource.value = row
  }

  async function runShell(action: (row: Resource | null) => Promise<string | null>): Promise<void> {
    const target = deps.captureSelection()
    if (!target) return
    shellBusy.value = true
    deps.errorMessage.value = ''
    try {
      const message = await action(target.resource)
      if (message && target.isCurrent()) deps.errorMessage.value = message
    } catch (error) {
      if (target.isCurrent()) deps.errorMessage.value = t('failedToOpen' /* i18n: 打开失败 */)
      console.error(error)
    } finally {
      shellBusy.value = false
    }
  }

  function onReveal(): void {
    void runShell(revealInFolder)
  }

  function onOpenDefault(): void {
    void runShell(isWork.value ? openAny : openLaunchOrPrimary)
  }

  function onOpenWith(): void {
    void runShell(openPrimaryWithOther)
  }

  function openCollections(): void {
    if (deps.captureSelection()) collectionOpen.value = true
  }

  function onMoreSelect(key: string | number): void {
    if (key === 'cover') {
      void deps.pickCoverImmediate()
      return
    }
    if (key === 'scrape') {
      openScrape(false)
      return
    }
    if (key === 'scrapeForce') {
      openScrape(true)
      return
    }
    if (key === 'collections') {
      openCollections()
      return
    }
    if (key === 'reveal') {
      onReveal()
      return
    }
    if (key === 'subtitle') {
      void pickSubtitle()
      return
    }
    if (key === 'openDefault') {
      onOpenDefault()
      return
    }
    if (key === 'openWith') {
      onOpenWith()
    }
  }

  async function handleDelete(): Promise<void> {
    const target = deps.captureSelection()
    if (!target) return
    const { id, resource: row } = target
    deleting.value = true
    deps.errorMessage.value = ''
    try {
      await deleteResource(id)
      library.invalidate({
        resources: [row.type],
        categories: [row.type],
        collections: true,
        home: true,
      })
      clearIfCurrent(target)
    } catch (error) {
      if (target.isCurrent()) deps.errorMessage.value = t('deleteFailed' /* i18n: 删除失败 */)
      console.error(error)
    } finally {
      deleting.value = false
    }
  }

  async function handleRestore(): Promise<void> {
    const target = deps.captureSelection()
    if (!target) return
    deleting.value = true
    deps.errorMessage.value = ''
    try {
      await restoreResource(target.id)
      library.invalidate({
        resources: true,
        categories: true,
        collections: true,
        home: true,
      })
      clearIfCurrent(target)
    } catch (error) {
      if (target.isCurrent()) deps.errorMessage.value = t('restoreFailed' /* i18n: 恢复失败 */)
      console.error(error)
    } finally {
      deleting.value = false
    }
  }

  async function handlePurge(): Promise<void> {
    const target = deps.captureSelection()
    if (!target) return
    deleting.value = true
    deps.errorMessage.value = ''
    try {
      await purgeResource(target.id)
      library.invalidate({
        resources: true,
        categories: true,
        collections: true,
        home: true,
      })
      clearIfCurrent(target)
    } catch (error) {
      if (target.isCurrent())
        deps.errorMessage.value = t('permanentDeleteFailed' /* i18n: 彻底删除失败 */)
      console.error(error)
    } finally {
      deleting.value = false
    }
  }

  function clearIfCurrent(target: NonNullable<ReturnType<CaptureInfoPanelSelection>>): void {
    if (!target.isCurrent()) return
    imageViewer.close()
    videoPlayer.close()
    selection.clear()
  }

  return {
    moreOptions,
    isImage,
    isVideo,
    isShellOpen,
    canShellOpen,
    shellBusy,
    shellActionLabel,
    wantsScrapeQuery,
    scrapeQueryPlaceholder,
    scrapeQueryEmptyHint,
    scrapeQuery,
    scrapeOpen,
    scrapeIds,
    scrapeForce,
    scrapePreferLatest,
    scrapeQueryHint,
    onScrapeApplied,
    avBusy,
    recognizeAvMetadata,
    timelineBusy,
    mapBusy,
    toggleTimeline,
    toggleMap,
    openViewerFromCover,
    reloadResource,
    deleting,
    handleDelete,
    handleRestore,
    handlePurge,
    thumbnailBusy,
    rebuildCurrentThumbnail,
    onMoreSelect,
    onOpenDefault,
    collectionOpen,
  }
}
