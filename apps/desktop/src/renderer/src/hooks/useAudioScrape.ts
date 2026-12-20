/** MusicBrainz 最小确认流：搜索候选 → 选择并预览 → 显式确认补全。 */
import { ref } from 'vue'
import {
  confirmAudioAlbum,
  previewAudioAlbum,
  searchAudioAlbum,
} from '@/infrastructure/http/audioOrganization'
import {
  audioErrorMessage,
  type AudioAlbumDetail,
  type AudioScrapeCandidate,
  type AudioScrapePreview,
} from '@/domain/audioOrganization'

export function useAudioScrape() {
  const candidates = ref<AudioScrapeCandidate[]>([])
  const selectedMbid = ref<string | null>(null)
  const preview = ref<AudioScrapePreview | null>(null)
  const searching = ref(false)
  const previewing = ref(false)
  const confirming = ref(false)
  const error = ref('')
  const confirmed = ref(false)
  let searchEpoch = 0
  let previewEpoch = 0

  function resetPreview(): void {
    previewEpoch += 1
    selectedMbid.value = null
    preview.value = null
    previewing.value = false
    confirmed.value = false
  }

  async function search(albumId: number, query: string): Promise<void> {
    const mine = ++searchEpoch
    resetPreview()
    candidates.value = []
    error.value = ''
    searching.value = true
    try {
      const items = await searchAudioAlbum(albumId, query)
      if (mine === searchEpoch) candidates.value = items
    } catch (cause) {
      if (mine === searchEpoch) error.value = audioErrorMessage(cause)
    } finally {
      if (mine === searchEpoch) searching.value = false
    }
  }

  async function selectCandidate(albumId: number, mbid: string): Promise<void> {
    const mine = ++previewEpoch
    selectedMbid.value = mbid
    preview.value = null
    previewing.value = true
    confirmed.value = false
    error.value = ''
    try {
      const result = await previewAudioAlbum(albumId, mbid)
      if (mine === previewEpoch) preview.value = result
    } catch (cause) {
      if (mine === previewEpoch) error.value = audioErrorMessage(cause)
    } finally {
      if (mine === previewEpoch) previewing.value = false
    }
  }

  async function confirm(albumId: number): Promise<AudioAlbumDetail | null> {
    const current = preview.value
    if (!current || confirming.value) return null
    confirming.value = true
    confirmed.value = false
    error.value = ''
    try {
      const updated = await confirmAudioAlbum(albumId, {
        mbid: current.release.mbid,
        expectedRevision: current.expectedRevision,
        overwrite: false,
      })
      candidates.value = []
      resetPreview()
      confirmed.value = true
      return updated
    } catch (cause) {
      error.value = audioErrorMessage(cause)
      return null
    } finally {
      confirming.value = false
    }
  }

  return {
    candidates,
    selectedMbid,
    preview,
    searching,
    previewing,
    confirming,
    error,
    confirmed,
    search,
    selectCandidate,
    confirm,
  }
}
