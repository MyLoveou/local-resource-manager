/** Comic reader panel actions: bookmarks and manual chapter ranges. */
import { ref, type Ref } from 'vue'
import { notify } from '@/application/notify'
import type { ComicBook } from '@/hooks/useComic'

interface Deps {
  resourceId: Ref<number>
  currentPage: Ref<number>
  book: Ref<ComicBook | null>
  addBookmark: (resourceId: number, page: number) => Promise<void>
  removeBookmark: (resourceId: number, bookmarkId: number) => Promise<void>
  addChapter: (
    resourceId: number,
    title: string,
    startPage: number,
    endPage: number,
    volume?: number | null,
  ) => Promise<void>
  removeChapter: (resourceId: number, chapterId: number) => Promise<void>
  failureMessage: string
}

export function useComicPanelActions(deps: Deps) {
  const busy = ref(false)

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

  return { busy, toggleCurrentBookmark, removeBookmarkItem, addChapterItem, removeChapterItem }
}
