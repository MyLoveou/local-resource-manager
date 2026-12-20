import { ref } from 'vue'
import {
  getPersonProfile,
  savePersonProfile,
  type PersonProfile,
  type PersonProfileInput,
} from '@/infrastructure/http/personProfiles'

export function usePersonProfile() {
  const profile = ref<PersonProfile | null>(null)
  const loading = ref(false)

  async function load(personId: number): Promise<void> {
    if (!personId) return
    loading.value = true
    try {
      profile.value = await getPersonProfile(personId)
    } catch {
      profile.value = null
    } finally {
      loading.value = false
    }
  }

  async function save(personId: number, input: PersonProfileInput): Promise<PersonProfile | null> {
    try {
      const saved = await savePersonProfile(personId, input)
      profile.value = saved
      return saved
    } catch {
      return null
    }
  }

  return { profile, loading, load, save }
}
