import { ref } from 'vue'
import { useVideoPlayerStore } from '@/application/stores/videoPlayer'
import { indexSubtitles, searchSubtitles, type SubtitleHit } from '@/infrastructure/http/ai'
import { useAiWork } from './useAiWork'

export function useSubtitleSearch() {
  const player = useVideoPlayerStore()
  const { job, follow } = useAiWork()
  const results = ref<SubtitleHit[] | null>(null)
  const busy = ref(false)
  const error = ref('')
  const query = ref('')

  async function search(): Promise<void> {
    if (!query.value.trim() || busy.value) return
    busy.value = true
    error.value = ''
    try {
      results.value = await searchSubtitles(query.value.trim())
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause)
    } finally {
      busy.value = false
    }
  }

  async function rebuild(): Promise<void> {
    if (busy.value) return
    busy.value = true
    error.value = ''
    let completed = false
    try {
      completed = await follow(indexSubtitles)
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause)
    } finally {
      busy.value = false
    }
    if (completed) await search()
  }

  function play(hit: SubtitleHit): void {
    player.open(hit.resourceId, [hit.resourceId], hit.fileId, {
      position: hit.startMs / 1000,
      trackId: hit.trackId,
    })
  }
  return { job, query, results, error, busy, search, rebuild, play }
}
