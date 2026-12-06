/** 漫画阅读：加载页列表、恢复并持久化当前页。 */
import { ref } from 'vue'
import {
  createComicChapter,
  deleteComicBookmark,
  deleteComicChapter,
  getComic,
  putComicProgress,
  resetComicProgress,
  upsertComicBookmark,
  type ComicBook,
} from '@/infrastructure/http/comics'
import { mapHttpError } from '@/application/notify/mapHttpError'
import { resolveLibraryMediaUrl } from '@/infrastructure/http/mediaUrl'

export type {
  ComicBook,
  ComicBookmark,
  ComicChapter,
  ComicPage,
} from '@/infrastructure/http/comics'

export function useComic() {
  const book = ref<ComicBook | null>(null)
  const loading = ref(true)
  const error = ref('')
  let saveTimer: ReturnType<typeof setTimeout> | null = null
  let pending: { resourceId: number; page: number } | null = null
  let generation = 0

  async function load(resourceId: number): Promise<void> {
    const current = ++generation
    loading.value = true
    error.value = ''
    book.value = null
    try {
      const next = await getComic(resourceId)
      if (current === generation) book.value = next
    } catch (caught) {
      if (current === generation) error.value = mapHttpError(caught).description ?? ''
    } finally {
      if (current === generation) loading.value = false
    }
  }

  async function persist(): Promise<void> {
    const job = pending
    pending = null
    if (!job) return
    try {
      const progress = await putComicProgress(job.resourceId, job.page)
      if (book.value && book.value.resourceId === job.resourceId) book.value.progress = progress
    } catch {
      // 进度是辅助状态：失败不打断阅读，下一次翻页会重试。
    }
  }

  /** 翻页后节流保存，避免连续翻页打出过多请求。 */
  function save(resourceId: number, page: number): void {
    pending = { resourceId, page }
    if (saveTimer) clearTimeout(saveTimer)
    saveTimer = setTimeout(() => {
      saveTimer = null
      void persist()
    }, 600)
  }

  /** 离开阅读页时立刻落盘，不等节流计时器。 */
  async function flush(): Promise<void> {
    if (saveTimer) {
      clearTimeout(saveTimer)
      saveTimer = null
    }
    await persist()
  }

  async function reset(resourceId: number): Promise<void> {
    await resetComicProgress(resourceId)
    if (book.value?.resourceId === resourceId) {
      book.value.progress = {
        currentPage: 0,
        totalPages: book.value.pages.length,
        completed: false,
      }
    }
  }

  async function addBookmark(resourceId: number, page: number, note?: string): Promise<void> {
    const bookmark = await upsertComicBookmark(resourceId, page, note)
    if (book.value?.resourceId !== resourceId) return
    const rest = book.value.bookmarks.filter((item) => item.id !== bookmark.id)
    book.value.bookmarks = [...rest, bookmark].sort((a, b) => a.page - b.page)
  }

  async function removeBookmark(resourceId: number, bookmarkId: number): Promise<void> {
    await deleteComicBookmark(resourceId, bookmarkId)
    if (book.value?.resourceId !== resourceId) return
    book.value.bookmarks = book.value.bookmarks.filter((item) => item.id !== bookmarkId)
  }

  async function addChapter(
    resourceId: number,
    title: string,
    startPage: number,
    endPage: number,
    volume?: number | null,
  ): Promise<void> {
    const chapter = await createComicChapter(resourceId, title, startPage, endPage, volume)
    if (book.value?.resourceId !== resourceId) return
    book.value.chapters = [...book.value.chapters, chapter].sort(
      (a, b) => (a.volume ?? 0) - (b.volume ?? 0) || a.startPage - b.startPage,
    )
  }

  async function removeChapter(resourceId: number, chapterId: number): Promise<void> {
    await deleteComicChapter(resourceId, chapterId)
    if (book.value?.resourceId !== resourceId) return
    book.value.chapters = book.value.chapters.filter((item) => item.id !== chapterId)
  }

  function pageUrl(resourceId: number, fileId: number): string {
    return resolveLibraryMediaUrl(`/library/resources/${resourceId}/files/${fileId}/content`)
  }

  return {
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
    addChapter,
    removeChapter,
  }
}
