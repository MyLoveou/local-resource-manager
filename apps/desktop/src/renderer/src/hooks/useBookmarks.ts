import { computed, ref } from 'vue'
import {
  createBookmarkFolder,
  deleteBookmark,
  deleteBookmarkFolder,
  deleteBookmarks,
  importBookmarks,
  importBrowserSource,
  listBookmarkFolders,
  listBookmarks,
  listBrowserSources,
  moveBookmarkFolder,
  moveBookmarks,
  renameBookmarkFolder,
  saveBookmark,
  type Bookmark,
  type BookmarkFolder,
  type BookmarkInput,
} from '@/infrastructure/http/bookmarks'
export interface BookmarkFolderNode extends Record<string, unknown> {
  key: string
  label: string
  count: number
  isLeaf?: boolean
  children?: BookmarkFolderNode[]
}

export function useBookmarks() {
  const rows = ref<Bookmark[]>([]),
    folderRows = ref<BookmarkFolder[]>([]),
    query = ref(''),
    folder = ref<string | null>(null)
  const folders = computed(() => {
    const counts = new Map<string, number>()
    for (const row of rows.value) {
      if (!row.folder) continue
      counts.set(row.folder, (counts.get(row.folder) ?? 0) + 1)
    }
    return folderRows.value
      .filter((item) => item.path)
      .map((item) => ({
        label: item.name,
        value: item.path,
        count: item.count ?? counts.get(item.path) ?? 0,
      }))
  })
  const folderTree = computed<BookmarkFolderNode[]>(() => {
    const roots: BookmarkFolderNode[] = []
    const byPath = new Map<string, BookmarkFolderNode>()
    for (const item of folderRows.value) {
      if (!item.path) continue
      const parts = item.path.split('/').filter(Boolean)
      let parent: BookmarkFolderNode[] = roots
      let path = ''
      for (const [index, part] of parts.entries()) {
        path = path ? `${path}/${part}` : part
        let node = byPath.get(path)
        if (!node) {
          node = { key: path, label: part, count: 0, children: [] }
          byPath.set(path, node)
          parent.push(node)
        }
        if (index === parts.length - 1) node.count = item.count
        parent = node.children ?? []
      }
    }
    markLeaves(roots)
    rollupCounts(roots)
    return roots
  })
  function markLeaves(nodes: BookmarkFolderNode[]): void {
    for (const node of nodes) {
      if (node.children?.length) {
        node.isLeaf = false
        markLeaves(node.children)
      } else {
        delete node.children
        node.isLeaf = true
      }
    }
  }
  function rollupCounts(nodes: BookmarkFolderNode[]): number {
    let total = 0
    for (const node of nodes) {
      const children = node.children ? rollupCounts(node.children) : 0
      node.count += children
      total += node.count
    }
    return total
  }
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
    const [items, folders] = await Promise.all([listBookmarks(), listBookmarkFolders()])
    rows.value = items
    folderRows.value = folders
    if (folder.value && !folders.some((item) => item.path === folder.value)) folder.value = null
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
  async function createGroup(path: string) {
    await createBookmarkFolder(path)
    await refresh()
    folder.value = path
  }
  async function renameGroup(path: string, newName: string) {
    const affected = await renameBookmarkFolder(path, newName)
    await refresh()
    const parent = path.includes('/') ? path.slice(0, path.lastIndexOf('/')) : ''
    const next = parent ? `${parent}/${newName}` : newName
    folder.value = next
    return affected
  }
  async function moveGroup(path: string, parentPath: string) {
    const affected = await moveBookmarkFolder(path, parentPath)
    await refresh()
    const name = path.split('/').pop() ?? path
    const next = parentPath ? `${parentPath}/${name}` : name
    if (folder.value === path || folder.value?.startsWith(`${path}/`)) {
      folder.value = next + (folder.value?.slice(path.length) ?? '')
    }
    return affected
  }
  async function removeGroup(path: string) {
    const affected = await deleteBookmarkFolder(path)
    await refresh()
    if (folder.value === path || folder.value?.startsWith(`${path}/`)) folder.value = null
    return affected
  }
  async function moveMany(ids: number[], target: string) {
    const moved = await moveBookmarks(ids, target)
    await refresh()
    return moved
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
    importMany,
    createGroup,
    renameGroup,
    moveGroup,
    removeGroup,
    moveMany,
    browserSources,
    importFromBrowser,
  }
}
export type { Bookmark }
