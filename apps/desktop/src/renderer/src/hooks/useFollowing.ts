/** 追更列表数据。 */
import { ref } from 'vue'

import { listFollowing, type FollowingItem } from '@/infrastructure/http/following'

export type { FollowingItem }

export function useFollowing() {
  const items = ref<FollowingItem[]>([])
  const loading = ref(false)
  const error = ref('')

  async function load(): Promise<void> {
    loading.value = true
    error.value = ''
    try {
      items.value = await listFollowing()
    } catch {
      error.value = 'load-failed'
    } finally {
      loading.value = false
    }
  }

  return { items, loading, error, load }
}
