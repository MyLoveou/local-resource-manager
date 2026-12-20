/** 作者详情：该作者的全部作品，按类型分组。 */
import { ref } from 'vue'
import { getAuthor } from '@/infrastructure/http/authors'
import type { AuthorProfile, CreditGroup, CreditItem } from '@/infrastructure/http/authors'
import { mapHttpError } from '@/application/notify/mapHttpError'

export type { AuthorProfile, CreditGroup, CreditItem }

export function useAuthorDetail() {
  const profile = ref<AuthorProfile | null>(null)
  const loading = ref(false)
  const error = ref('')

  async function load(name: string): Promise<void> {
    if (!name) return
    loading.value = true
    error.value = ''
    try {
      profile.value = await getAuthor(name)
    } catch (cause) {
      error.value = mapHttpError(cause).description ?? ''
      profile.value = null
    } finally {
      loading.value = false
    }
  }

  return { profile, loading, error, load }
}
