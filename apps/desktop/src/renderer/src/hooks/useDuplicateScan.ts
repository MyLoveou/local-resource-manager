import { ref } from 'vue'
import client from '@/infrastructure/http/client'
import { batchResources } from '@/infrastructure/http/resources'
import { useLibraryStore } from '@/application/stores/library'
export { resolveLibraryMediaUrl } from '@/infrastructure/http/mediaUrl'
type Item = { id: number; title: string; preview: string; distance: number }
export function useDuplicateScan() {
  const groups = ref<Item[][]>([]),
    busy = ref(false),
    selected = ref<number[]>([]),
    error = ref(''),
    summary = ref('')
  const library = useLibraryStore()
  async function scan() {
    busy.value = true
    error.value = ''
    selected.value = []
    try {
      const { data } = await client.post<{ groups: Item[][]; failed: number; scanned: number }>(
        '/ai/duplicates/scan',
        null,
        { timeout: 0 },
      )
      groups.value = data.groups
      summary.value = data.scanned + ' / ' + data.failed
    } catch (e) {
      error.value = String(e)
    } finally {
      busy.value = false
    }
  }
  async function trash() {
    const ids = [...selected.value]
    if (groups.value.some((g) => g.every((x) => ids.includes(x.id)))) return
    busy.value = true
    error.value = ''
    try {
      const result = await batchResources('trash', ids)
      const done = new Set(result.ok)
      groups.value = groups.value
        .map((g) => g.filter((x) => !done.has(x.id)))
        .filter((g) => g.length > 1)
      selected.value = []
      library.invalidate({ resources: ['image'], home: true })
      if (result.failed.length) error.value = JSON.stringify(result.failed)
    } catch (e) {
      error.value = String(e)
    } finally {
      busy.value = false
    }
  }
  return { groups, busy, selected, error, summary, scan, trash }
}
