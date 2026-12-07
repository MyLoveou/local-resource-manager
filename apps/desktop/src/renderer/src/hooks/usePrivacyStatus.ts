import { computed } from 'vue'
import { usePrivacyStore } from '@/application/stores/privacy'

export function usePrivacyStatus() {
  const privacy = usePrivacyStore()
  return {
    configured: computed(() => privacy.configured),
    unlocked: computed(() => privacy.unlocked),
    locked: computed(() => privacy.locked),
    checked: computed(() => privacy.checked),
    refresh: privacy.refresh,
    lock: privacy.lock,
  }
}
