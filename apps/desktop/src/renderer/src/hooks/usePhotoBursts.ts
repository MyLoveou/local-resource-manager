import { ref } from 'vue'
import { listPhotoBursts, type PhotoBurstGroup } from '@/infrastructure/http/photoBursts'
import { resolveLibraryMediaUrl } from '@/infrastructure/http/mediaUrl'

export function usePhotoBursts() {
  const groups = ref<PhotoBurstGroup[]>([])
  const loading = ref(false)
  const error = ref('')

  async function load(limit = 30): Promise<void> {
    loading.value = true
    error.value = ''
    try {
      groups.value = await listPhotoBursts({ limit })
    } catch (err) {
      error.value = err instanceof Error ? err.message : String(err)
    } finally {
      loading.value = false
    }
  }

  return { groups, loading, error, load, resolveMedia: resolveLibraryMediaUrl }
}
