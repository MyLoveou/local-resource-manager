import { ref } from 'vue'
import {
  getAuthorProfile,
  saveAuthorProfile,
  type AuthorProfileData,
} from '@/infrastructure/http/authors'

export function useAuthorProfile() {
  const profile = ref<AuthorProfileData | null>(null)

  async function load(name: string): Promise<void> {
    if (!name) return
    try {
      profile.value = await getAuthorProfile(name)
    } catch {
      profile.value = null
    }
  }

  async function save(
    name: string,
    payload: { bio: string; avatarUrl: string; links: string[] },
  ): Promise<AuthorProfileData | null> {
    try {
      const saved = await saveAuthorProfile(name, payload)
      profile.value = saved
      return saved
    } catch {
      return null
    }
  }

  return { profile, load, save }
}
