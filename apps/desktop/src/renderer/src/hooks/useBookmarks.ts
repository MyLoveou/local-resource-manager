import { computed, ref } from 'vue'
import {
  listBookmarks,
  saveBookmark,
  deleteBookmark,
  importBookmarks,
  listBrowserSources,
  importBrowserSource,
  type Bookmark,
  type BookmarkInput,
} from '@/infrastructure/http/bookmarks'
export function useBookmarks() {
  const rows = ref<Bookmark[]>([]),
    query = ref(''),
    folder = ref<string | null>(null)
  const folders = computed(() =>
    [...new Set(rows.value.map((x) => x.folder).filter((x): x is string => !!x))]
      .sort()
      .map((value) => ({ label: value, value })),
  )
  const filtered = computed(() =>
    rows.value.filter(
      (x) =>
        (!folder.value || x.folder === folder.value) &&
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
  async function importMany(items: BookmarkInput[]) {
    const result = await importBookmarks(items)
    await refresh()
    return result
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
    filtered,
    refresh,
    save,
    remove,
    importMany,
    browserSources,
    importFromBrowser,
  }
}
export type { Bookmark }
