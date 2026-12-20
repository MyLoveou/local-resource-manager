/** 扮演者详情：关联作品按类型分组，并带角色名。 */
import { ref } from 'vue'
import { getPersonCredits } from '@/infrastructure/http/persons'
import type { PersonCredits } from '@/infrastructure/http/persons'
import type { CreditGroup, CreditItem } from '@/infrastructure/http/authors'
import { mapHttpError } from '@/application/notify/mapHttpError'

export type { PersonCredits, CreditGroup, CreditItem }

export function usePersonCredits() {
  const credits = ref<PersonCredits | null>(null)
  const loading = ref(false)
  const error = ref('')

  async function load(id: number): Promise<void> {
    if (!id) return
    loading.value = true
    error.value = ''
    try {
      credits.value = await getPersonCredits(id)
    } catch (cause) {
      error.value = mapHttpError(cause).description ?? ''
      credits.value = null
    } finally {
      loading.value = false
    }
  }

  return { credits, loading, error, load }
}
