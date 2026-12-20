import client from './client'
import type { components } from '@/domain/api-schema'
export type Bookmark = components['schemas']['Bookmark']
export type BookmarkInput = components['schemas']['BookmarkInput']
const base = '/library/bookmarks'

export interface BookmarkFolder {
  path: string
  name: string
  parentPath: string
  position: number
  count: number
}

export const listBookmarks = async () => (await client.get<Bookmark[]>(base)).data

export async function listBookmarkFolders(): Promise<BookmarkFolder[]> {
  return (await client.get<BookmarkFolder[]>(base + '/folders')).data
}

export function saveBookmark(id: number | null, body: BookmarkInput) {
  return id === null ? client.post(base, body) : client.put(base + '/' + id, body)
}

export function deleteBookmark(id: number) {
  return client.delete(base + '/' + id)
}

export async function deleteBookmarks(ids: number[]): Promise<number> {
  return (await client.post<{ removed: number }>(base + '/batch-delete', { ids })).data.removed
}

export async function createBookmarkFolder(path: string): Promise<BookmarkFolder> {
  return (await client.post<BookmarkFolder>(base + '/folders', { path })).data
}

export async function renameBookmarkFolder(path: string, newName: string): Promise<number> {
  return (await client.post<{ affected: number }>(base + '/folders/rename', { path, newName })).data
    .affected
}

export async function moveBookmarkFolder(path: string, parentPath: string): Promise<number> {
  return (await client.post<{ affected: number }>(base + '/folders/move', { path, parentPath }))
    .data.affected
}

export async function deleteBookmarkFolder(path: string): Promise<number> {
  return (await client.post<{ affected: number }>(base + '/folders/delete', { path })).data.affected
}

export async function moveBookmarks(ids: number[], folder: string): Promise<number> {
  return (await client.post<{ moved: number }>(base + '/move', { ids, folder })).data.moved
}

export interface BookmarkImportResult {
  added: number
  skipped: number
}
export async function importBookmarks(items: BookmarkInput[]) {
  return (await client.post<BookmarkImportResult>(base + '/import', items)).data
}

export interface BrowserBookmarkSource {
  id: string
  browser: string
  profile: string
  count: number
}

export async function listBrowserSources(): Promise<BrowserBookmarkSource[]> {
  return (await client.get<BrowserBookmarkSource[]>(base + '/browser-sources')).data
}

export async function importBrowserSource(sourceId: string): Promise<BookmarkImportResult> {
  return (await client.post<BookmarkImportResult>(base + '/browser-import', { sourceId })).data
}
