/** 漫画阅读：页列表与资源级阅读进度。 */
import client from './client'

export interface ComicPage {
  index: number
  fileId: number
  format: string
  width?: number | null
  height?: number | null
}

export interface ComicProgress {
  currentPage: number
  totalPages: number
  completed: boolean
}

export interface ComicBookmark {
  id: number
  page: number
  note?: string | null
  createdAt?: string | null
}

export interface ComicChapter {
  id: number
  title: string
  startPage: number
  endPage: number
  volume?: number | null
}

export interface ComicVolumeCover {
  volume: number
  page: number
  fileId: number
  explicit: boolean
}

export type ComicAutoSplitMode = 'chapters' | 'fallback' | 'none'

export interface ComicAutoSplitResult {
  mode: ComicAutoSplitMode
  reason?: 'no_source_names' | 'no_markers' | 'order_conflict' | null
  detected: number
  created: number
  skipped: number
  pages: number
  chapters: ComicChapter[]
  volumeCovers: ComicVolumeCover[]
}

export interface ComicBook {
  resourceId: number
  title: string
  pages: ComicPage[]
  progress: ComicProgress
  bookmarks: ComicBookmark[]
  chapters: ComicChapter[]
  volumeCovers: ComicVolumeCover[]
}

export async function getComic(resourceId: number): Promise<ComicBook> {
  const { data } = await client.get<ComicBook>(`/library/resources/${resourceId}/comic`)
  return data
}

export async function putComicProgress(resourceId: number, page: number): Promise<ComicProgress> {
  const { data } = await client.put<ComicProgress>(
    `/library/resources/${resourceId}/comic/progress`,
    { page },
  )
  return data
}

export async function resetComicProgress(resourceId: number): Promise<void> {
  await client.delete(`/library/resources/${resourceId}/comic/progress`)
}

export async function upsertComicBookmark(
  resourceId: number,
  page: number,
  note?: string,
): Promise<ComicBookmark> {
  const { data } = await client.post<ComicBookmark>(
    `/library/resources/${resourceId}/comic/bookmarks`,
    { page, note },
  )
  return data
}

export async function deleteComicBookmark(resourceId: number, bookmarkId: number): Promise<void> {
  await client.delete(`/library/resources/${resourceId}/comic/bookmarks/${bookmarkId}`)
}

export async function updateComicBookmark(
  resourceId: number,
  bookmarkId: number,
  note: string | null,
): Promise<ComicBookmark> {
  const { data } = await client.patch<ComicBookmark>(
    `/library/resources/${resourceId}/comic/bookmarks/${bookmarkId}`,
    { note },
  )
  return data
}

export async function createComicChapter(
  resourceId: number,
  title: string,
  startPage: number,
  endPage: number,
  volume?: number | null,
): Promise<ComicChapter> {
  const { data } = await client.post<ComicChapter>(
    `/library/resources/${resourceId}/comic/chapters`,
    { title, startPage, endPage, volume },
  )
  return data
}

export async function deleteComicChapter(resourceId: number, chapterId: number): Promise<void> {
  await client.delete(`/library/resources/${resourceId}/comic/chapters/${chapterId}`)
}

export async function autoSplitComicChapters(
  resourceId: number,
  chunkSize?: number | null,
): Promise<ComicAutoSplitResult> {
  const { data } = await client.post<ComicAutoSplitResult>(
    `/library/resources/${resourceId}/comic/chapters/auto-split`,
    chunkSize == null ? {} : { chunkSize },
  )
  return data
}

export async function putComicVolumeCover(
  resourceId: number,
  volume: number,
  page: number,
): Promise<ComicVolumeCover> {
  const { data } = await client.put<ComicVolumeCover>(
    `/library/resources/${resourceId}/comic/volume-covers/${volume}`,
    { page },
  )
  return data
}

export async function deleteComicVolumeCover(resourceId: number, volume: number): Promise<void> {
  await client.delete(`/library/resources/${resourceId}/comic/volume-covers/${volume}`)
}
