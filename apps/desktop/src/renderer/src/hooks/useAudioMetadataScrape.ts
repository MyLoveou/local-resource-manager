/** 艺术家/录音 MusicBrainz：搜索 → 预览 → 确认（默认只补缺）。 */
import { ref } from 'vue'
import {
  confirmAudioArtist,
  confirmAudioRecording,
  previewAudioArtist,
  previewAudioRecording,
  searchAudioArtist,
  searchAudioRecording,
} from '@/infrastructure/http/audioOrganization'
import {
  audioErrorMessage,
  type AudioAlbumTrack,
  type AudioArtistDetail,
  type AudioArtistScrapeCandidate,
  type AudioArtistScrapePreview,
  type AudioRecordingScrapeCandidate,
  type AudioRecordingScrapePreview,
} from '@/domain/audioOrganization'

export function useAudioArtistScrape() {
  const candidates = ref<AudioArtistScrapeCandidate[]>([])
  const selectedMbid = ref<string | null>(null)
  const preview = ref<AudioArtistScrapePreview | null>(null)
  const searching = ref(false)
  const previewing = ref(false)
  const confirming = ref(false)
  const error = ref('')
  const confirmed = ref(false)
  let searchEpoch = 0
  let previewEpoch = 0

  function reset(): void {
    searchEpoch += 1
    previewEpoch += 1
    candidates.value = []
    selectedMbid.value = null
    preview.value = null
    searching.value = false
    previewing.value = false
    error.value = ''
    confirmed.value = false
  }

  async function search(artistId: number, query: string): Promise<void> {
    const mine = ++searchEpoch
    previewEpoch += 1
    candidates.value = []
    selectedMbid.value = null
    preview.value = null
    previewing.value = false
    confirmed.value = false
    error.value = ''
    searching.value = true
    try {
      const items = await searchAudioArtist(artistId, query)
      if (mine === searchEpoch) candidates.value = items
    } catch (cause) {
      if (mine === searchEpoch) error.value = audioErrorMessage(cause)
    } finally {
      if (mine === searchEpoch) searching.value = false
    }
  }

  async function selectCandidate(artistId: number, mbid: string): Promise<void> {
    const mine = ++previewEpoch
    selectedMbid.value = mbid
    preview.value = null
    previewing.value = true
    confirmed.value = false
    error.value = ''
    try {
      const result = await previewAudioArtist(artistId, mbid)
      if (mine === previewEpoch) preview.value = result
    } catch (cause) {
      if (mine === previewEpoch) error.value = audioErrorMessage(cause)
    } finally {
      if (mine === previewEpoch) previewing.value = false
    }
  }

  async function confirm(artistId: number): Promise<AudioArtistDetail | null> {
    const current = preview.value
    if (!current || confirming.value) return null
    confirming.value = true
    confirmed.value = false
    error.value = ''
    try {
      const updated = await confirmAudioArtist(artistId, {
        mbid: current.candidate.mbid,
        overwrite: false,
      })
      candidates.value = []
      selectedMbid.value = null
      preview.value = null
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
    reset,
    search,
    selectCandidate,
    confirm,
  }
}

export function useAudioRecordingScrape() {
  const candidates = ref<AudioRecordingScrapeCandidate[]>([])
  const selectedMbid = ref<string | null>(null)
  const preview = ref<AudioRecordingScrapePreview | null>(null)
  const searching = ref(false)
  const previewing = ref(false)
  const confirming = ref(false)
  const error = ref('')
  let searchEpoch = 0
  let previewEpoch = 0

  function reset(): void {
    searchEpoch += 1
    previewEpoch += 1
    candidates.value = []
    selectedMbid.value = null
    preview.value = null
    searching.value = false
    previewing.value = false
    error.value = ''
  }

  async function search(resourceId: number, query: string): Promise<void> {
    const mine = ++searchEpoch
    previewEpoch += 1
    candidates.value = []
    selectedMbid.value = null
    preview.value = null
    previewing.value = false
    error.value = ''
    searching.value = true
    try {
      const items = await searchAudioRecording(resourceId, query)
      if (mine === searchEpoch) candidates.value = items
    } catch (cause) {
      if (mine === searchEpoch) error.value = audioErrorMessage(cause)
    } finally {
      if (mine === searchEpoch) searching.value = false
    }
  }

  async function selectCandidate(resourceId: number, mbid: string): Promise<void> {
    const mine = ++previewEpoch
    selectedMbid.value = mbid
    preview.value = null
    previewing.value = true
    error.value = ''
    try {
      const result = await previewAudioRecording(resourceId, mbid)
      if (mine === previewEpoch) preview.value = result
    } catch (cause) {
      if (mine === previewEpoch) error.value = audioErrorMessage(cause)
    } finally {
      if (mine === previewEpoch) previewing.value = false
    }
  }

  async function confirm(resourceId: number): Promise<AudioAlbumTrack | null> {
    const current = preview.value
    if (!current || confirming.value) return null
    confirming.value = true
    error.value = ''
    try {
      const updated = await confirmAudioRecording(resourceId, {
        mbid: current.candidate.mbid,
        overwrite: false,
      })
      candidates.value = []
      selectedMbid.value = null
      preview.value = null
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
    reset,
    search,
    selectCandidate,
    confirm,
  }
}
