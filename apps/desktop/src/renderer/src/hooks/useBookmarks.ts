import { computed, ref } from 'vue'
import {
  listBookmarks,
  saveBookmark,
  deleteBookmark,
  deleteBookmarks,
  importBookmarks,
  renameBookmarkFolder,
  deleteBookmarkFolder,
  listBrowserSources,
  importBrowserSource,
  type Bookmark,
  type BookmarkInput,
} from '@/infrastructure/http/bookmarks'
export interface BookmarkFolderNode extends Record<string, unknown> {
  key: string
  label: string
  count: number
  children: BookmarkFolderNode[]
}

export function useBookmarks() {
  const rows = ref<Bookmark[]>([]),
    query = ref(''),
    folder = ref<string | null>(null)
  const folders = computed(() => {
    const counts = new Map<string, number>()
    for (const row of rows.value) {
      if (!row.folder) continue
      counts.set(row.folder, (counts.get(row.folder) ?? 0) + 1)
    }
    return [...counts.entries()]
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([value, count]) => ({ label: value, value, count }))
  })
  const folderTree = computed<BookmarkFolderNode[]>(() => {
    const roots: BookmarkFolderNode[] = []
    const byPath = new Map<string, BookmarkFolderNode>()
    for (const row of rows.value) {
      if (!row.folder) continue
      const parts = row.folder.split('/').filter(Boolean)
      let parent: BookmarkFolderNode[] = roots
      let path = ''
      for (const part of parts) {
        path = path ? `${path}/${part}` : part
        let node = byPath.get(path)
        if (!node) {
          node = { key: path, label: part, count: 0, children: [] }
          byPath.set(path, node)
          parent.push(node)
        }
        node.count += 1
        parent = node.children
      }
    }
    return roots
  })
  const filtered = computed(() =>
    rows.value.filter(
      (x) =>
        (!folder.value || x.folder === folder.value || x.folder.startsWith(`${folder.value}/`)) &&
        [x.title, x.url, x.folder]
          .join(' ')
          .toLowerCase()
          .includes(query.value.trim().toLowerCase()),
    ),
  )
  async function refresh() {
    rows.value = await listBookmarks()
    if (!folders.value.some((x) => x.value === folder.value)) folder.value = null
  }
  async function save(id: number | null, body: BookmarkInput) {
    await saveBookmark(id, body)
    await refresh()
  }
  async function remove(id: number) {
    await deleteBookmark(id)
    await refresh()
  }
  async function removeMany(ids: number[]) {
    const removed = await deleteBookmarks(ids)
    await refresh()
    return removed
  }
  async function importMany(items: BookmarkInput[]) {
    const result = await importBookmarks(items)
    await refresh()
    return result
  }
  async function renameGroup(path: string, newName: string) {
    const affected = await renameBookmarkFolder(path, newName)
    await refresh()
    folder.value =
      folder.value === path ? newName : (folder.value?.replace(`${path}/`, `${newName}/`) ?? null)
    return affected
  }
  async function removeGroup(path: string) {
    const affected = await deleteBookmarkFolder(path)
    await refresh()
    if (folder.value === path || folder.value?.startsWith(`${path}/`)) folder.value = null
    return affected
  }
  async function browserSources() {
    return listBrowserSources()
  }
  async function importFromBrowser(sourceId: string) {
    const result = await importBrowserSource(sourceId)
    await refresh()
    return result
  }
  return {
    query,
    folder,
    folders,
    folderTree,
    filtered,
    refresh,
    save,
    remove,
    removeMany,
    renameGroup,
    removeGroup,
    importMany,
    browserSources,
    importFromBrowser,
  }
}
export type { Bookmark }
