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

export interface ComicBook {
  resourceId: number
  title: string
  pages: ComicPage[]
  progress: ComicProgress
  bookmarks: ComicBookmark[]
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
