/** 漫画阅读器状态：阅读偏好、分页/双页/滚动、进度恢复与保存、预加载与全屏。 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { t } from '@/i18n'
import { useComic, type ComicPage } from '@/hooks/useComic'
import { useComicPanelActions } from '@/hooks/useComicPanelActions'
import {
  canComicStep,
  clampComicPage,
  comicPageAtLine,
  comicSideOffset,
  comicSpread,
  comicStepTarget,
  parseComicReaderDirection,
  parseComicReaderFit,
  parseComicReaderMode,
  type ComicReaderDirection,
  type ComicReaderFit,
  type ComicReaderMode,
} from '@/domain/comicReader'

export function useComicReader(resourceId: () => number) {
  const {
    book,
    loading,
    error,
    load,
    save,
    flush,
    reset,
    pageUrl,
    addBookmark,
    removeBookmark,
    updateBookmarkNote,
    addChapter,
    removeChapter,
    autoSplitChapters,
    setVolumeCover,
    clearVolumeCover,
  } = useComic()

  const readerId = computed(resourceId)
  const current = ref(0)
  const mode = ref<ComicReaderMode>(parseComicReaderMode(localStorage.getItem('comic:mode')))
  const fit = ref<ComicReaderFit>(parseComicReaderFit(localStorage.getItem('comic:fit')))
  const direction = ref<ComicReaderDirection>(
    parseComicReaderDirection(localStorage.getItem('comic:direction')),
  )
  const thumbsOpen = ref(false)
  const fullscreen = ref(false)
  const restoredFrom = ref(0)
  const {
    busy: bookmarkBusy,
    splitHint,
    toggleCurrentBookmark,
    removeBookmarkItem,
    saveCurrentNote,
    updateBookmarkNoteItem,
    addChapterItem,
    removeChapterItem,
    autoSplitItem,
    setVolumeCoverItem,
    clearVolumeCoverItem,
  } = useComicPanelActions({
    resourceId: readerId,
    currentPage: current,
    book,
    addBookmark,
    removeBookmark,
    updateBookmarkNote,
    addChapter,
    removeChapter,
    autoSplitChapters,
    setVolumeCover,
    clearVolumeCover,
    failureMessage: t('operationFailed' /* i18n: 操作失败 */),
  })
  const failed = ref(new Set<number>())
  const viewport = ref<HTMLElement | null>(null)
  const pageEls: (HTMLElement | null)[] = []
  let ready = false
  let syncing = false
  let scrollDriven = false
  let scrollRaf = 0

  const modes = computed<{ value: ComicReaderMode; label: string }[]>(() => [
    { value: 'single', label: t('singlePage' /* i18n: 单页 */) },
    { value: 'double', label: t('doublePage' /* i18n: 双页 */) },
    { value: 'scroll', label: t('continuousScroll' /* i18n: 连续滚动 */) },
  ])
  const fitOptions = computed(() => [
    { label: t('fitPage' /* i18n: 适应页面 */), value: 'contain' },
    { label: t('fitWidth' /* i18n: 适应宽度 */), value: 'width' },
    { label: t('fitHeight' /* i18n: 适应高度 */), value: 'height' },
  ])
  const total = computed(() => book.value?.pages.length ?? 0)
  const spread = computed<ComicPage[]>(() =>
    comicSpread(book.value?.pages ?? [], current.value, mode.value, direction.value),
  )

  function goTo(index: number): void {
    current.value = clampComicPage(index, total.value)
  }
  function step(delta: number): void {
    goTo(comicStepTarget(current.value, delta, mode.value, total.value))
  }
  function sideStep(side: -1 | 1): void {
    step(comicSideOffset(side, direction.value))
  }
  function sideDisabled(side: -1 | 1): boolean {
    return !canComicStep(current.value, side, mode.value, direction.value, total.value)
  }
  function go(index: number): void {
    goTo(index)
  }
  function setMode(value: ComicReaderMode): void {
    mode.value = value
    localStorage.setItem('comic:mode', value)
    if (value === 'scroll') void nextTick(() => scrollToPage(current.value, false))
  }
  function toggleDirection(): void {
    direction.value = direction.value === 'rtl' ? 'ltr' : 'rtl'
    localStorage.setItem('comic:direction', direction.value)
  }
  function toggleThumbs(): void {
    thumbsOpen.value = !thumbsOpen.value
  }
  function dismissResume(): void {
    restoredFrom.value = 0
  }
  function setPageEl(el: unknown, index: number): void {
    pageEls[index] = (el as HTMLElement | null) ?? null
  }
  function scrollToPage(index: number, smooth: boolean): void {
    const el = pageEls[index]
    if (!el) return
    syncing = true
    el.scrollIntoView({ block: 'start', behavior: smooth ? 'smooth' : 'auto' })
    window.setTimeout(
      () => {
        syncing = false
      },
      smooth ? 450 : 60,
    )
  }
  function onScroll(): void {
    if (mode.value !== 'scroll' || syncing || !viewport.value) return
    if (scrollRaf) return
    scrollRaf = requestAnimationFrame(() => {
      scrollRaf = 0
      const host = viewport.value
      if (!host) return
      const line = host.getBoundingClientRect().top + host.clientHeight * 0.35
      const tops = pageEls.map((el) => (el ? el.getBoundingClientRect().top : null))
      const found = comicPageAtLine(tops, line)
      if (found !== current.value) {
        scrollDriven = true
        current.value = found
      }
    })
  }
  function markFailed(index: number): void {
    failed.value = new Set(failed.value).add(index)
  }
  function retryPage(index: number): void {
    const next = new Set(failed.value)
    next.delete(index)
    failed.value = next
  }
  async function restart(): Promise<void> {
    restoredFrom.value = 0
    goTo(0)
    if (Number.isFinite(readerId.value)) await reset(readerId.value).catch(() => undefined)
  }
  function reload(): void {
    void open(readerId.value)
  }
  function preload(index: number): void {
    const pages = book.value?.pages ?? []
    for (const offset of [1, 2, -1]) {
      const page = pages[index + offset]
      if (!page) continue
      const image = new Image()
      image.src = pageUrl(readerId.value, page.fileId)
    }
  }
  async function toggleFullscreen(): Promise<void> {
    try {
      if (document.fullscreenElement) await document.exitFullscreen()
      else await document.documentElement.requestFullscreen()
    } catch {
      // 浏览器/窗口不允许全屏时保持当前布局。
    }
  }
  function onFullscreenChange(): void {
    fullscreen.value = Boolean(document.fullscreenElement)
  }
  function onKey(event: KeyboardEvent): void {
    const target = event.target as HTMLElement | null
    if (
      target &&
      (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName))
    )
      return
    if (event.key === 'ArrowLeft') sideStep(-1)
    else if (event.key === 'ArrowRight') sideStep(1)
    else if (event.key === 'PageDown' || event.key === ' ') {
      event.preventDefault()
      step(1)
    } else if (event.key === 'PageUp') step(-1)
    else if (event.key === 'Home') goTo(0)
    else if (event.key === 'End') goTo(total.value - 1)
    else if (event.key.toLowerCase() === 'f') void toggleFullscreen()
  }
  function onVisibility(): void {
    if (document.visibilityState === 'hidden') void flush()
  }

  watch(current, (page) => {
    if (!ready) return
    if (Number.isFinite(readerId.value)) save(readerId.value, page)
    preload(page)
    if (scrollDriven) {
      scrollDriven = false
      return
    }
    if (mode.value === 'scroll' && !syncing) void nextTick(() => scrollToPage(page, true))
  })
  watch(mode, () => preload(current.value))

  async function open(id: number): Promise<void> {
    ready = false
    failed.value = new Set()
    pageEls.length = 0
    current.value = 0
    restoredFrom.value = 0
    if (!Number.isFinite(id)) {
      error.value = t('resourceNotFound' /* i18n: 资源不存在 */)
      loading.value = false
      return
    }
    await load(id)
    if (!book.value) return
    current.value = clampComicPage(book.value.progress.currentPage, total.value)
    restoredFrom.value = current.value > 0 ? current.value + 1 : 0
    ready = true
    preload(current.value)
    if (mode.value === 'scroll') void nextTick(() => scrollToPage(current.value, false))
  }

  watch(readerId, (id) => {
    splitHint.value = ''
    void open(id)
  })

  onMounted(async () => {
    window.addEventListener('keydown', onKey)
    window.addEventListener('resize', onScroll)
    document.addEventListener('fullscreenchange', onFullscreenChange)
    document.addEventListener('visibilitychange', onVisibility)
    await open(readerId.value)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('keydown', onKey)
    window.removeEventListener('resize', onScroll)
    document.removeEventListener('fullscreenchange', onFullscreenChange)
    document.removeEventListener('visibilitychange', onVisibility)
    if (scrollRaf) cancelAnimationFrame(scrollRaf)
    void flush()
  })

  return {
    resourceId: readerId,
    book,
    loading,
    error,
    current,
    mode,
    fit,
    direction,
    thumbsOpen,
    fullscreen,
    restoredFrom,
    failed,
    viewport,
    bookmarkBusy,
    splitHint,
    total,
    modes,
    fitOptions,
    spread,
    pageUrl,
    go,
    setMode,
    setPageEl,
    onScroll,
    markFailed,
    retryPage,
    restart,
    reload,
    sideDisabled,
    sideStep,
    toggleDirection,
    toggleThumbs,
    dismissResume,
    toggleFullscreen,
    toggleCurrentBookmark,
    removeBookmarkItem,
    saveCurrentNote,
    updateBookmarkNoteItem,
    addChapterItem,
    removeChapterItem,
    autoSplitItem,
    setVolumeCoverItem,
    clearVolumeCoverItem,
  }
}
