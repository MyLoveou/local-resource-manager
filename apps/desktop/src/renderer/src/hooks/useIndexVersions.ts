import { onMounted, ref } from 'vue'
import { getIndexVersions, restoreIndexVersion, type IndexVersion } from '@/infrastructure/http/ai'
import { useAiWork } from './useAiWork'

export function useIndexVersions() {
  const versions = ref<IndexVersion[]>([])
  const error = ref('')
  const busy = ref(false)
  const { follow } = useAiWork()

  async function load(): Promise<void> {
    try {
      versions.value = await getIndexVersions()
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause)
    }
  }

  async function restore(id: number): Promise<void> {
    if (busy.value) return
    busy.value = true
    error.value = ''
    try {
      if (await follow(() => restoreIndexVersion(id))) await load()
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause)
    } finally {
      busy.value = false
    }
  }

  onMounted(load)
  return { versions, error, busy, load, restore }
}
