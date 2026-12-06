import client from './client'
import type { components } from '@/domain/api-schema'
export type Bookmark = components['schemas']['Bookmark']
export type BookmarkInput = components['schemas']['BookmarkInput']
const path = '/library/bookmarks'
export const listBookmarks = async () => (await client.get<Bookmark[]>(path)).data
export function saveBookmark(id: number | null, body: BookmarkInput) {
  return id === null ? client.post(path, body) : client.put(path + '/' + id, body)
}
export function deleteBookmark(id: number) {
  return client.delete(path + '/' + id)
}

export async function deleteBookmarks(ids: number[]): Promise<number> {
  return (await client.post<{ removed: number }>(path + '/batch-delete', { ids })).data.removed
}
export async function renameBookmarkFolder(path: string, newName: string): Promise<number> {
  return (
    await client.post<{ affected: number }>(path + '/folders/rename', { path, new_name: newName })
  ).data.affected
}

export async function deleteBookmarkFolder(path: string): Promise<number> {
  return (await client.post<{ affected: number }>(path + '/folders/delete', { path })).data.affected
}

export interface BookmarkImportResult {
  added: number
  skipped: number
}
export async function importBookmarks(items: BookmarkInput[]) {
  return (await client.post<BookmarkImportResult>(path + '/import', items)).data
}

export interface BrowserBookmarkSource {
  id: string
  browser: string
  profile: string
  count: number
}

export async function listBrowserSources(): Promise<BrowserBookmarkSource[]> {
  return (await client.get<BrowserBookmarkSource[]>(path + '/browser-sources')).data
}

export async function importBrowserSource(sourceId: string): Promise<BookmarkImportResult> {
  return (
    await client.post<BookmarkImportResult>(path + '/browser-import', { source_id: sourceId })
  ).data
}
