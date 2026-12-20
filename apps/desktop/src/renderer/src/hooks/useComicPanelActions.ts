/** Comic reader panel actions: page notes, bookmarks, chapters, auto-split, volume covers. */
import { ref, type Ref } from 'vue'
import { notify } from '@/application/notify'
import { normalizeComicNote } from '@/domain/comicReading'
import { t } from '@/i18n'
import type { ComicAutoSplitResult, ComicBook } from '@/hooks/useComic'

interface Deps {
  resourceId: Ref<number>
  currentPage: Ref<number>
  book: Ref<ComicBook | null>
  addBookmark: (resourceId: number, page: number, note?: string) => Promise<void>
  removeBookmark: (resourceId: number, bookmarkId: number) => Promise<void>
  updateBookmarkNote: (resourceId: number, bookmarkId: number, note: string | null) => Promise<void>
  addChapter: (
    resourceId: number,
    title: string,
    startPage: number,
    endPage: number,
    volume?: number | null,
  ) => Promise<void>
  removeChapter: (resourceId: number, chapterId: number) => Promise<void>
  autoSplitChapters: (
    resourceId: number,
    chunkSize?: number | null,
  ) => Promise<ComicAutoSplitResult>
  setVolumeCover: (resourceId: number, volume: number, page: number) => Promise<void>
  clearVolumeCover: (resourceId: number, volume: number) => Promise<void>
  failureMessage: string
}

function splitMessage(result: ComicAutoSplitResult, chunkSize: number | null): string {
  if (result.mode === 'chapters') {
    return result.created > 0
      ? t(
          'comicAutoSplitCreated' /* i18n: 已识别 {detected} 章，新建 {created} 章，跳过 {skipped} 个已有范围 */,
          { detected: result.detected, created: result.created, skipped: result.skipped },
        )
      : t('comicAutoSplitUnchanged' /* i18n: 已识别 {detected} 章，均与现有章节重叠 */, {
          detected: result.detected,
        })
  }
  if (result.mode === 'fallback') {
    return t(
      'comicAutoSplitFallback' /* i18n: 未识别到章节标记，已按每 {size} 页拆分为 {created} 章 */,
      { size: chunkSize ?? '', created: result.created },
    )
  }
  if (result.reason === 'order_conflict') {
    return t(
      'comicAutoSplitOrderConflict' /* i18n: 章节标记与页序冲突，未拆分；请手动建章或填写每 N 页 */,
    )
  }
  if (result.reason === 'no_source_names') {
    return t('comicAutoSplitNoPageNames' /* i18n: 缺少原始页名，无法识别章节；可填写每 N 页等分 */)
  }
  return t('comicAutoSplitNoMarkers' /* i18n: 未识别到章节标记，可填写每 N 页等分或手动建章 */)
}

export function useComicPanelActions(deps: Deps) {
  const busy = ref(false)
  const splitHint = ref('')

  async function run(action: () => Promise<void>): Promise<void> {
    if (busy.value || deps.resourceId.value <= 0) return
    busy.value = true
    try {
      await action()
    } catch {
      notify.toast.error(deps.failureMessage)
    } finally {
      busy.value = false
    }
  }

  async function toggleCurrentBookmark(): Promise<void> {
    const resourceId = deps.resourceId.value
    const existing = deps.book.value?.bookmarks.find((item) => item.page === deps.currentPage.value)
    await run(() =>
      existing
        ? deps.removeBookmark(resourceId, existing.id)
        : deps.addBookmark(resourceId, deps.currentPage.value),
    )
  }

  async function removeBookmarkItem(bookmarkId: number): Promise<void> {
    await run(() => deps.removeBookmark(deps.resourceId.value, bookmarkId))
  }

  async function saveCurrentNote(note: string): Promise<void> {
    const resourceId = deps.resourceId.value
    const normalized = normalizeComicNote(note)
    const existing = deps.book.value?.bookmarks.find((item) => item.page === deps.currentPage.value)
    await run(async () => {
      if (existing) {
        if ((existing.note ?? null) === normalized) return
        await deps.updateBookmarkNote(resourceId, existing.id, normalized)
      } else if (normalized) {
        await deps.addBookmark(resourceId, deps.currentPage.value, normalized)
      }
    })
  }

  async function updateBookmarkNoteItem(bookmarkId: number, note: string | null): Promise<void> {
    await run(() =>
      deps.updateBookmarkNote(deps.resourceId.value, bookmarkId, normalizeComicNote(note)),
    )
  }

  async function addChapterItem(
    title: string,
    startPage: number,
    endPage: number,
    volume?: number | null,
  ): Promise<void> {
    await run(() => deps.addChapter(deps.resourceId.value, title, startPage, endPage, volume))
  }

  async function removeChapterItem(chapterId: number): Promise<void> {
    await run(() => deps.removeChapter(deps.resourceId.value, chapterId))
  }

  async function autoSplitItem(chunkSize: number | null): Promise<void> {
    if (busy.value || deps.resourceId.value <= 0) return
    busy.value = true
    try {
      const result = await deps.autoSplitChapters(deps.resourceId.value, chunkSize)
      splitHint.value = splitMessage(result, chunkSize)
    } catch {
      notify.toast.error(deps.failureMessage)
    } finally {
      busy.value = false
    }
  }

  async function setVolumeCoverItem(volume: number): Promise<void> {
    await run(() => deps.setVolumeCover(deps.resourceId.value, volume, deps.currentPage.value))
  }

  async function clearVolumeCoverItem(volume: number): Promise<void> {
    await run(() => deps.clearVolumeCover(deps.resourceId.value, volume))
  }

  return {
    busy,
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
  }
}
