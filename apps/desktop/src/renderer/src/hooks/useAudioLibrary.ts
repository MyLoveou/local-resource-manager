/** 音频组织数据获取：列表/详情/时间线分页与过期响应丢弃。 */
import { ref } from 'vue'
import {
  getAudioAlbum,
  getAudioArtist,
  getAudioTimeline,
  listAudioAlbums,
  listAudioArtists,
  organizeExistingAudio,
} from '@/infrastructure/http/audioOrganization'
import {
  audioErrorMessage,
  mergeAudioTimelinePages,
  type AudioAlbum,
  type AudioAlbumDetail,
  type AudioArtist,
  type AudioArtistDetail,
  type AudioTimeline,
} from '@/domain/audioOrganization'

const ALBUM_PAGE_SIZE = 24
const ARTIST_PAGE_SIZE = 40
const TIMELINE_PAGE_SIZE = 30

export function useAudioAlbums() {
  const albums = ref<AudioAlbum[]>([])
  const total = ref(0)
  const loading = ref(false)
  const loadingMore = ref(false)
  const organizing = ref(false)
  const error = ref('')
  const query = ref('')
  let generation = 0

  async function organizeExisting(): Promise<{
    scanned: number
    organized: number
    skipped: number
  } | null> {
    if (organizing.value) return null
    organizing.value = true
    error.value = ''
    try {
      const result = await organizeExistingAudio()
      await load()
      return result
    } catch (cause) {
      error.value = audioErrorMessage(cause)
      return null
    } finally {
      organizing.value = false
    }
  }

  async function load(): Promise<void> {
    const mine = ++generation
    loading.value = true
    loadingMore.value = false
    error.value = ''
    try {
      const page = await listAudioAlbums({
        q: query.value.trim() || undefined,
        limit: ALBUM_PAGE_SIZE,
        offset: 0,
      })
      if (mine !== generation) return
      albums.value = page.items ?? []
      total.value = page.total
    } catch (cause) {
      if (mine !== generation) return
      albums.value = []
      total.value = 0
      error.value = audioErrorMessage(cause)
    } finally {
      if (mine === generation) loading.value = false
    }
  }

  async function loadMore(): Promise<void> {
    if (loading.value || loadingMore.value || albums.value.length >= total.value) return
    const mine = generation
    loadingMore.value = true
    error.value = ''
    try {
      const page = await listAudioAlbums({
        q: query.value.trim() || undefined,
        limit: ALBUM_PAGE_SIZE,
        offset: albums.value.length,
      })
      if (mine !== generation) return
      const seen = new Set(albums.value.map((album) => album.id))
      albums.value.push(...(page.items ?? []).filter((album) => !seen.has(album.id)))
      total.value = page.total
    } catch (cause) {
      if (mine === generation) error.value = audioErrorMessage(cause)
    } finally {
      if (mine === generation) loadingMore.value = false
    }
  }

  return {
    albums,
    total,
    loading,
    loadingMore,
    organizing,
    error,
    query,
    load,
    loadMore,
    organizeExisting,
  }
}

export function useAudioArtists() {
  const artists = ref<AudioArtist[]>([])
  const total = ref(0)
  const loading = ref(false)
  const loadingMore = ref(false)
  const error = ref('')
  const query = ref('')
  let generation = 0

  async function load(): Promise<void> {
    const mine = ++generation
    loading.value = true
    loadingMore.value = false
    error.value = ''
    try {
      const page = await listAudioArtists({
        q: query.value.trim() || undefined,
        limit: ARTIST_PAGE_SIZE,
        offset: 0,
      })
      if (mine !== generation) return
      artists.value = page.items ?? []
      total.value = page.total
    } catch (cause) {
      if (mine !== generation) return
      artists.value = []
      total.value = 0
      error.value = audioErrorMessage(cause)
    } finally {
      if (mine === generation) loading.value = false
    }
  }

  async function loadMore(): Promise<void> {
    if (loading.value || loadingMore.value || artists.value.length >= total.value) return
    const mine = generation
    loadingMore.value = true
    error.value = ''
    try {
      const page = await listAudioArtists({
        q: query.value.trim() || undefined,
        limit: ARTIST_PAGE_SIZE,
        offset: artists.value.length,
      })
      if (mine !== generation) return
      const seen = new Set(artists.value.map((artist) => artist.id))
      artists.value.push(...(page.items ?? []).filter((artist) => !seen.has(artist.id)))
      total.value = page.total
    } catch (cause) {
      if (mine === generation) error.value = audioErrorMessage(cause)
    } finally {
      if (mine === generation) loadingMore.value = false
    }
  }

  return { artists, total, loading, loadingMore, error, query, load, loadMore }
}

export function useAudioAlbumDetail() {
  const album = ref<AudioAlbumDetail | null>(null)
  const loading = ref(false)
  const error = ref('')
  let generation = 0

  async function load(albumId: number): Promise<void> {
    const mine = ++generation
    loading.value = true
    error.value = ''
    try {
      const row = await getAudioAlbum(albumId)
      if (mine !== generation) return
      album.value = row
    } catch (cause) {
      if (mine !== generation) return
      album.value = null
      error.value = audioErrorMessage(cause)
    } finally {
      if (mine === generation) loading.value = false
    }
  }

  function replace(next: AudioAlbumDetail): void {
    album.value = next
    error.value = ''
  }

  return { album, loading, error, load, replace }
}

export function useAudioArtistDetail() {
  const artist = ref<AudioArtistDetail | null>(null)
  const loading = ref(false)
  const error = ref('')
  let generation = 0

  async function load(artistId: number): Promise<void> {
    const mine = ++generation
    loading.value = true
    error.value = ''
    try {
      const row = await getAudioArtist(artistId)
      if (mine !== generation) return
      artist.value = row
    } catch (cause) {
      if (mine !== generation) return
      artist.value = null
      error.value = audioErrorMessage(cause)
    } finally {
      if (mine === generation) loading.value = false
    }
  }

  function replace(next: AudioArtistDetail): void {
    artist.value = next
    error.value = ''
  }

  return { artist, loading, error, load, replace }
}

export function useAudioTimeline() {
  const timeline = ref<AudioTimeline | null>(null)
  const loading = ref(false)
  const loadingMore = ref(false)
  const error = ref('')
  let generation = 0

  async function load(): Promise<void> {
    const mine = ++generation
    loading.value = true
    loadingMore.value = false
    error.value = ''
    try {
      const page = await getAudioTimeline({ limit: TIMELINE_PAGE_SIZE })
      if (mine !== generation) return
      timeline.value = page
    } catch (cause) {
      if (mine !== generation) return
      timeline.value = null
      error.value = audioErrorMessage(cause)
    } finally {
      if (mine === generation) loading.value = false
    }
  }

  async function loadMore(): Promise<void> {
    const current = timeline.value
    if (!current || !current.hasMore || !current.nextCursor || loading.value || loadingMore.value) {
      return
    }
    const mine = generation
    loadingMore.value = true
    error.value = ''
    try {
      const page = await getAudioTimeline({
        limit: TIMELINE_PAGE_SIZE,
        cursor: current.nextCursor,
      })
      if (mine !== generation) return
      timeline.value = mergeAudioTimelinePages(timeline.value, page)
    } catch (cause) {
      if (mine === generation) error.value = audioErrorMessage(cause)
    } finally {
      if (mine === generation) loadingMore.value = false
    }
  }

  return { timeline, loading, loadingMore, error, load, loadMore }
}
