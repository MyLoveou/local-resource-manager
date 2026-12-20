import { ref } from 'vue'
import {
  importBrowserSource,
  listBrowserSources,
  type BrowserBookmarkSource,
} from '@/infrastructure/http/bookmarks'

export function useBookmarkBrowserImport() {
  const sources = ref<BrowserBookmarkSource[]>([])
  const importing = ref('')
  const loading = ref(false)

  async function load() {
    loading.value = true
    try {
      sources.value = await listBrowserSources()
    } finally {
      loading.value = false
    }
  }

  async function importSource(sourceId: string) {
    if (importing.value) return null
    importing.value = sourceId
    try {
      return await importBrowserSource(sourceId)
    } finally {
      importing.value = ''
    }
  }

  return { sources, importing, loading, load, importSource }
}
