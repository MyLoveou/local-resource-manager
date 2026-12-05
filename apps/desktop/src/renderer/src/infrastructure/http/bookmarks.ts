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
