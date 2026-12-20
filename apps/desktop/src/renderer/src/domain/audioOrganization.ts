/** 音频组织纯逻辑与生成的 API 类型别名。 */
import type { components } from './api-schema'

type Schemas = components['schemas']

export type AudioAlbum = Schemas['AudioAlbum']
export type AudioAlbumDetail = Schemas['AudioAlbumDetail']
export type AudioAlbumPage = Schemas['AudioAlbumPage']
export type AudioArtist = Schemas['AudioArtist']
export type AudioArtistDetail = Schemas['AudioArtistDetail']
export type AudioArtistPage = Schemas['AudioArtistPage']
export type AudioArtistCredit = Schemas['AudioArtistCredit']
export type AudioAlbumTrack = Schemas['AudioTrack']
export type AudioTimeline = Schemas['AudioTimeline']
export type AudioTimelineDay = Schemas['AudioTimelineDay']
export type AudioTrackPatch = Schemas['AudioTrackPatch']
export type AudioTrackPatchResult = Schemas['AudioTrackPatchResult']
export type AudioScrapeCandidate = Schemas['AudioScrapeCandidate']
export type AudioScrapePreview = Schemas['AudioScrapePreview']
export type AudioScrapeReleaseTrack = Schemas['AudioScrapeReleaseTrack']
export type AudioArtistScrapeCandidate = Schemas['AudioArtistScrapeCandidate']
export type AudioArtistScrapePreview = Schemas['AudioArtistScrapePreview']
export type AudioRecordingScrapeCandidate = Schemas['AudioRecordingScrapeCandidate']
export type AudioRecordingScrapePreview = Schemas['AudioRecordingScrapePreview']

type ArtistName = Pick<AudioArtistCredit, 'name' | 'credit'>

export function audioErrorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error)
}

export function audioCreditName(artist: ArtistName): string {
  return artist.credit?.trim() || artist.name
}

export function audioArtistNames(artists?: readonly ArtistName[] | null): string {
  return (artists ?? []).map(audioCreditName).filter(Boolean).join(' / ')
}

export function audioAlbumArtistLine(album: Pick<AudioAlbum, 'artists'>): string {
  return audioArtistNames(album.artists)
}

export function audioTrackPosition(
  track: Pick<AudioAlbumTrack, 'discNumber' | 'trackNumber'>,
): string {
  const disc = track.discNumber
  const number = track.trackNumber
  if (disc != null && number != null) return `${disc}-${String(number).padStart(2, '0')}`
  if (number != null) return String(number).padStart(2, '0')
  if (disc != null) return `${disc}`
  return '—'
}

export function formatAudioDuration(seconds?: number | null): string {
  if (seconds == null || !Number.isFinite(seconds) || seconds <= 0) return '—'
  const whole = Math.floor(seconds)
  const hours = Math.floor(whole / 3600)
  const minutes = Math.floor((whole % 3600) / 60)
  const secs = whole % 60
  const padded = String(secs).padStart(2, '0')
  return hours > 0
    ? `${hours}:${String(minutes).padStart(2, '0')}:${padded}`
    : `${minutes}:${padded}`
}

function compareOptionalNumber(a?: number | null, b?: number | null): number {
  if (a == null && b == null) return 0
  if (a == null) return 1
  if (b == null) return -1
  return a - b
}

export function compareAudioTracks(a: AudioAlbumTrack, b: AudioAlbumTrack): number {
  return (
    compareOptionalNumber(a.discNumber, b.discNumber) ||
    compareOptionalNumber(a.trackNumber, b.trackNumber) ||
    a.resourceId - b.resourceId
  )
}

/** 将后续 keyset 页并入已有时间线：同发行日跨页合并，未知日期也去重追加。 */
export function mergeAudioTimelinePages(
  current: AudioTimeline | null,
  page: AudioTimeline,
): AudioTimeline {
  if (current == null) return page
  const dayMap = new Map<string, { date: string; albums: AudioAlbum[]; ids: Set<number> }>()
  for (const day of current.days ?? []) {
    const ids = new Set((day.albums ?? []).map((album) => album.id))
    dayMap.set(day.date, { date: day.date, albums: [...(day.albums ?? [])], ids })
  }
  for (const day of page.days ?? []) {
    let target = dayMap.get(day.date)
    if (!target) {
      target = { date: day.date, albums: [], ids: new Set<number>() }
      dayMap.set(day.date, target)
    }
    for (const album of day.albums ?? []) {
      if (target.ids.has(album.id)) continue
      target.ids.add(album.id)
      target.albums.push(album)
    }
  }
  const unknown = [...(current.unknownAlbums ?? [])]
  const unknownIds = new Set(unknown.map((album) => album.id))
  for (const album of page.unknownAlbums ?? []) {
    if (unknownIds.has(album.id)) continue
    unknownIds.add(album.id)
    unknown.push(album)
  }
  return {
    days: [...dayMap.values()]
      .sort((a, b) => b.date.localeCompare(a.date))
      .map((day) => ({
        date: day.date,
        count: day.albums.length,
        albums: day.albums,
      })),
    unknownCount: unknown.length,
    unknownAlbums: unknown,
    total: Math.max(current.total, page.total),
    hasMore: page.hasMore,
    nextCursor: page.nextCursor ?? null,
  }
}
