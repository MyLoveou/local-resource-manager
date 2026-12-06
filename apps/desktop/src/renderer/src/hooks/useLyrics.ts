/** 当前音频资源的歌词；无 sidecar 时 lines 为空。 */
import { ref, watch, type Ref } from 'vue'
import { parseLyrics, type LyricLine } from '@/domain/lyrics'
import { getLyrics } from '@/infrastructure/http/lyrics'

export function useLyrics(
  resourceId: () => number | null,
  active: () => boolean,
): {
  lines: Ref<LyricLine[]>
  plainText: Ref<string>
  source: Ref<'file' | 'embedded' | null>
  loading: Ref<boolean>
} {
  const lines = ref<LyricLine[]>([])
  const plainText = ref('')
  const source = ref<'file' | 'embedded' | null>(null)
  const loading = ref(false)
  let requestId = 0

  async function load(id: number | null): Promise<void> {
    const current = ++requestId
    if (id == null) {
      lines.value = []
      plainText.value = ''
      source.value = null
      return
    }
    loading.value = true
    try {
      const payload = await getLyrics(id)
      if (current !== requestId) return
      const parsed = payload ? parseLyrics(payload.content, payload.format) : []
      lines.value = parsed
      plainText.value =
        payload && parsed.length === 0 && payload.content.trim() ? payload.content.trim() : ''
      source.value = payload?.source ?? 'file'
    } catch {
      if (current === requestId) {
        lines.value = []
        plainText.value = ''
        source.value = null
      }
    } finally {
      if (current === requestId) loading.value = false
    }
  }

  watch(
    [resourceId, active],
    ([id, visible]) => {
      if (visible) void load(id)
      else {
        requestId += 1
        lines.value = []
        plainText.value = ''
        source.value = null
      }
    },
    { immediate: true },
  )

  return { lines, plainText, source, loading }
}
