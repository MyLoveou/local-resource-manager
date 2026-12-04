import { ref } from 'vue'
import client from '@/infrastructure/http/client'

export function useImportRules() {
  const patterns = ref('')
  const bytes = ref(0)
  const error = ref('')
  const busy = ref(false)
  const ready = ref(false)
  async function sync(save = false) {
    busy.value = true
    error.value = ''
    try {
      const url = '/library/import-suggestions/rules'
      const { data } = save
        ? await client.put(url, {
            patterns: patterns.value
              .split(',')
              .map((s) => s.trim())
              .filter(Boolean),
            minBytes: bytes.value,
          })
        : await client.get(url)
      patterns.value = (data.patterns ?? []).join(', ')
      bytes.value = data.minBytes ?? 0
      ready.value = true
    } catch (cause) {
      error.value = String(cause)
    } finally {
      busy.value = false
    }
  }
  return { patterns, bytes, error, busy, ready, sync }
}
