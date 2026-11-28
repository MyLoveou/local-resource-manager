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
import { getResource, invalidateResourceCache, rebuildThumbnail } from '@/infrastructure/http'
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
  consumeKindOf,
  needsScrapeQuery,
  scrapeQueryEmptyHint as queryEmptyHintFor,
  scrapeQueryPlaceholder as queryPlaceholderFor,
} from '@/domain'
import type { DropdownOption } from 'naive-ui'
import type { Resource } from '@/domain'

export function useInfoPanelActions(deps: {
  selectedId: Ref<number | null>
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
    if (isWork.value) return t('faa24d115fe5f8f3')
    return hasLaunch.value ? t('6287b16d68222a13') : t('fe5713fd68887100')
  })
  const revealLabel = computed(() => (isWork.value ? t('fc41777045f7b4f4') : t('225f198f36dc33dc')))
  const canScrape = computed(() => {
    const type = deps.resource.value?.type
    return type === 'video' || type === 'anime' || type === 'image'
  })
  const wantsScrapeQuery = computed(() => needsScrapeQuery(deps.resource.value?.type))
  const scrapeQueryPlaceholder = computed(() => queryPlaceholderFor(deps.resource.value?.type))
  const scrapeQueryEmptyHint = computed(() => queryEmptyHintFor(deps.resource.value?.type))

  const scrapeBusy = ref(false)
  const scrapeOpen = ref(false)
  const scrapeIds = ref<number[]>([])
  const scrapeForce = ref(false)
  const scrapePreferLatest = ref(false)
  const scrapeQuery = ref('')
  const scrapeQueryHint = ref('')

  function openScrape(force: boolean): void {
    const id = deps.resource.value?.id
    if (id == null) return
    const typed = wantsScrapeQuery.value ? scrapeQuery.value.trim() : ''
    if (deps.resource.value?.type === 'image' && !typed && !deps.resource.value.scrapePending) {
      deps.errorMessage.value = t('ee2621793d0090e1')
      return
    }
    deps.errorMessage.value = ''
    scrapeQueryHint.value = typed
    scrapeForce.value = force || typed.length > 0
    scrapePreferLatest.value = !scrapeForce.value && deps.resource.value?.scrapePending === true
    scrapeIds.value = [id]
    scrapeOpen.value = true
  }

  async function onScrapeApplied(): Promise<void> {
    const id = deps.resource.value?.id
    if (id == null) return
    invalidateResourceCache(id)
    deps.resource.value = await getResource(id)
    deps.applyResourceToDraft(deps.resource.value)
  }

  const moreOptions = computed((): DropdownOption[] => {
    const items: DropdownOption[] = []
    if (deps.canChangeCover.value)
      items.push({
        label: t('775482643ac7c28a'),
        key: 'cover',
      })
    if (canScrape.value) {
      items.push({
        label: deps.resource.value?.scrapePending ? t('9dd8416925ba2d2e') : t('a51118e60f8beba2'),
        key: 'scrape',
        disabled: scrapeBusy.value,
      })
      if (deps.resource.value?.scrapePending) {
        items.push({
          label: t('9b96fa804ac4c402'),
          key: 'scrapeForce',
          disabled: scrapeBusy.value,
        })
      }
    }
    items.push({
      label: t('7ee3c7692a020eb1'),
      key: 'collections',
    })
    if (isVideo.value)
      items.push({
        label: t('5d7ed28cea759cff'),
        key: 'subtitle',
        disabled: subtitleBusy.value,
      })
    if (isImage.value || isShellOpen.value || consume.value === 'overlay-model') {
      items.push({
        label: t('b14c1da92bf8cc6a'),
        key: 'openDefault',
        disabled: shellBusy.value,
      })
      if (!isWork.value) {
        items.push({
          label: t('c1281c5e841595fe'),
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
    const id = deps.selectedId.value
    if (id === null) return
    thumbnailBusy.value = true
    try {
      const result = await rebuildThumbnail(id)
      invalidateResourceCache(id)
      deps.resource.value = await getResource(id)
      if (result.failed) notify.toast.error(t('a5deb3ed542cf424'))
      else if (result.skipped) notify.toast.warning(t('56ee843a01944e1a'))
      else notify.toast.success(t('6ed79b7900861f5f'))
    } catch (error) {
      notify.fromError(error, {
        context: t('881e6c3ab0ed7ecf'),
      })
    } finally {
      thumbnailBusy.value = false
    }
  }

  async function toggleTimeline(checked: boolean): Promise<void> {
    const id = deps.selectedId.value
    if (id === null) return
    timelineBusy.value = true
    try {
      const patched = await patchResource(id, {
        timelineVisible: checked,
      })
      deps.resource.value = patched
      deps.applyResourceToDraft(patched)
      library.invalidate({
        resources: [patched.type],
        home: true,
      })
    } catch (error) {
      notify.fromError(error, {
        context: t('10beb05d08509c8b'),
      })
    } finally {
      timelineBusy.value = false
    }
  }

  async function toggleMap(checked: boolean): Promise<void> {
    const id = deps.selectedId.value
    if (id === null) return
    mapBusy.value = true
    try {
      const patched = await patchResource(id, {
        mapVisible: checked,
      })
      deps.resource.value = patched
      deps.applyResourceToDraft(patched)
      library.invalidate({
        resources: [patched.type],
        savedViews: true,
        home: true,
      })
    } catch (error) {
      notify.fromError(error, {
        context: t('10beb05d08509c8b'),
      })
    } finally {
      mapBusy.value = false
    }
  }

  async function pickSubtitle(): Promise<void> {
    const id = deps.selectedId.value
    if (id === null || !isVideo.value) return
    const paths = (await window.electron.selectFiles([SUBTITLE_FILE_FILTER])) ?? []
    const path = paths[0]
    if (!path) return
    subtitleBusy.value = true
    deps.errorMessage.value = ''
    try {
      const updated = await addSubtitle(id, path)
      if (deps.selectedId.value !== id) return
      deps.resource.value = updated
    } catch (error) {
      deps.errorMessage.value = t('bea334068d57ca74')
      console.error(error)
    } finally {
      subtitleBusy.value = false
    }
  }

  function openViewerFromCover(): void {
    const row = deps.resource.value
    const id = row?.id
    if (id == null || row?.type !== 'image') return
    const bound = imageViewer.boundImageIds()
    const ids = bound.includes(id) ? bound : [id]
    void openResource(row, { playlist: ids })
  }

  async function reloadResource(): Promise<void> {
    const id = deps.selectedId.value
    if (id == null) return
    const row = await getResource(id)
    if (deps.selectedId.value === id) deps.resource.value = row
  }

  async function runShell(action: (row: Resource | null) => Promise<string | null>): Promise<void> {
    shellBusy.value = true
    deps.errorMessage.value = ''
    try {
      const message = await action(deps.resource.value)
      if (message) deps.errorMessage.value = message
    } catch (error) {
      deps.errorMessage.value = t('0de17b144ea3b2bd')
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
    if (deps.resource.value?.id != null) collectionOpen.value = true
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
    const id = deps.selectedId.value
    const row = deps.resource.value
    if (id === null || row === null) return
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
      imageViewer.close()
      videoPlayer.close()
      selection.clear()
    } catch (error) {
      deps.errorMessage.value = t('e92f4e5c60f5768f')
      console.error(error)
    } finally {
      deleting.value = false
    }
  }

  async function handleRestore(): Promise<void> {
    const id = deps.selectedId.value
    if (id === null) return
    deleting.value = true
    deps.errorMessage.value = ''
    try {
      await restoreResource(id)
      library.invalidate({
        resources: true,
        categories: true,
        collections: true,
        home: true,
      })
      imageViewer.close()
      videoPlayer.close()
      selection.clear()
    } catch (error) {
      deps.errorMessage.value = t('6535a1ee7720d838')
      console.error(error)
    } finally {
      deleting.value = false
    }
  }

  async function handlePurge(): Promise<void> {
    const id = deps.selectedId.value
    if (id === null) return
    deleting.value = true
    deps.errorMessage.value = ''
    try {
      await purgeResource(id)
      library.invalidate({
        resources: true,
        categories: true,
        collections: true,
        home: true,
      })
      imageViewer.close()
      videoPlayer.close()
      selection.clear()
    } catch (error) {
      deps.errorMessage.value = t('5d31aa4755662398')
      console.error(error)
    } finally {
      deleting.value = false
    }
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
