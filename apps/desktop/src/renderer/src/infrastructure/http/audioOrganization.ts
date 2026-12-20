/** 音频组织：专辑、艺术家、发行日时间线、手工归属与 MusicBrainz 确认。 */
import client from './client'
import type {
  AudioAlbumDetail,
  AudioAlbumPage,
  AudioArtistScrapeCandidate,
  AudioArtistScrapePreview,
  AudioArtistDetail,
  AudioArtistPage,
  AudioRecordingScrapeCandidate,
  AudioRecordingScrapePreview,
  AudioAlbumTrack,
  AudioScrapeCandidate,
  AudioScrapePreview,
  AudioTimeline,
  AudioTrackPatch,
  AudioTrackPatchResult,
} from '@/domain/audioOrganization'

export interface AudioAlbumListParams {
  q?: string
  artistId?: number
  limit?: number
  offset?: number
}

export interface AudioArtistListParams {
  q?: string
  limit?: number
  offset?: number
}

export interface AudioTimelineParams {
  limit?: number
  cursor?: string | null
  year?: number
  month?: number
  artistId?: number
}

export interface AudioConfirmInput {
  mbid: string
  expectedRevision: number
  overwrite?: boolean
}

export interface AudioMetadataConfirmInput {
  mbid: string
  overwrite?: boolean
}

export interface AudioOrganizeResult {
  scanned: number
  organized: number
  skipped: number
}

export async function organizeExistingAudio(): Promise<AudioOrganizeResult> {
  const { data } = await client.post<AudioOrganizeResult>('/library/audio/organize')
  return data
}

export async function listAudioAlbums(params: AudioAlbumListParams = {}): Promise<AudioAlbumPage> {
  const { data } = await client.get<AudioAlbumPage>('/library/audio/albums', { params })
  return data
}

export async function getAudioAlbum(albumId: number): Promise<AudioAlbumDetail> {
  const { data } = await client.get<AudioAlbumDetail>(`/library/audio/albums/${albumId}`)
  return data
}

export async function listAudioArtists(
  params: AudioArtistListParams = {},
): Promise<AudioArtistPage> {
  const { data } = await client.get<AudioArtistPage>('/library/audio/artists', { params })
  return data
}

export async function getAudioArtist(artistId: number): Promise<AudioArtistDetail> {
  const { data } = await client.get<AudioArtistDetail>(`/library/audio/artists/${artistId}`)
  return data
}

export async function getAudioTimeline(params: AudioTimelineParams = {}): Promise<AudioTimeline> {
  const { data } = await client.get<AudioTimeline>('/library/audio/timeline', { params })
  return data
}

export async function patchAudioTrack(
  resourceId: number,
  patch: AudioTrackPatch,
): Promise<AudioTrackPatchResult> {
  const { data } = await client.patch<AudioTrackPatchResult>(
    `/library/audio/tracks/${resourceId}`,
    patch,
  )
  return data
}

export async function searchAudioAlbum(
  albumId: number,
  query?: string,
): Promise<AudioScrapeCandidate[]> {
  const { data } = await client.post<{ items?: AudioScrapeCandidate[] }>(
    `/library/audio/albums/${albumId}/scrape/search`,
    { query: query?.trim() || null },
  )
  return data.items ?? []
}

export async function previewAudioAlbum(
  albumId: number,
  mbid: string,
): Promise<AudioScrapePreview> {
  const { data } = await client.post<AudioScrapePreview>(
    `/library/audio/albums/${albumId}/scrape/preview`,
    { mbid },
  )
  return data
}

export async function confirmAudioAlbum(
  albumId: number,
  input: AudioConfirmInput,
): Promise<AudioAlbumDetail> {
  const { data } = await client.post<AudioAlbumDetail>(
    `/library/audio/albums/${albumId}/scrape/confirm`,
    {
      mbid: input.mbid,
      expectedRevision: input.expectedRevision,
      confirmed: true,
      overwrite: input.overwrite ?? false,
    },
  )
  return data
}

export async function setAudioAlbumCover(albumId: number, path: string): Promise<AudioAlbumDetail> {
  const { data } = await client.put<AudioAlbumDetail>(`/library/audio/albums/${albumId}/cover`, {
    path,
  })
  return data
}

export async function removeAudioAlbumCover(albumId: number): Promise<AudioAlbumDetail> {
  const { data } = await client.delete<AudioAlbumDetail>(`/library/audio/albums/${albumId}/cover`)
  return data
}

export async function setAudioArtistImage(
  artistId: number,
  path: string,
): Promise<AudioArtistDetail> {
  const { data } = await client.put<AudioArtistDetail>(`/library/audio/artists/${artistId}/image`, {
    path,
  })
  return data
}

export async function removeAudioArtistImage(artistId: number): Promise<AudioArtistDetail> {
  const { data } = await client.delete<AudioArtistDetail>(
    `/library/audio/artists/${artistId}/image`,
  )
  return data
}

export async function searchAudioArtist(
  artistId: number,
  query?: string,
): Promise<AudioArtistScrapeCandidate[]> {
  const { data } = await client.post<{ items?: AudioArtistScrapeCandidate[] }>(
    `/library/audio/artists/${artistId}/scrape/search`,
    { query: query?.trim() || null },
  )
  return data.items ?? []
}

export async function previewAudioArtist(
  artistId: number,
  mbid: string,
): Promise<AudioArtistScrapePreview> {
  const { data } = await client.post<AudioArtistScrapePreview>(
    `/library/audio/artists/${artistId}/scrape/preview`,
    { mbid },
  )
  return data
}

export async function confirmAudioArtist(
  artistId: number,
  input: AudioMetadataConfirmInput,
): Promise<AudioArtistDetail> {
  const { data } = await client.post<AudioArtistDetail>(
    `/library/audio/artists/${artistId}/scrape/confirm`,
    {
      mbid: input.mbid,
      confirmed: true,
      overwrite: input.overwrite ?? false,
    },
  )
  return data
}

export async function searchAudioRecording(
  resourceId: number,
  query?: string,
): Promise<AudioRecordingScrapeCandidate[]> {
  const { data } = await client.post<{ items?: AudioRecordingScrapeCandidate[] }>(
    `/library/audio/tracks/${resourceId}/scrape/search`,
    { query: query?.trim() || null },
  )
  return data.items ?? []
}

export async function previewAudioRecording(
  resourceId: number,
  mbid: string,
): Promise<AudioRecordingScrapePreview> {
  const { data } = await client.post<AudioRecordingScrapePreview>(
    `/library/audio/tracks/${resourceId}/scrape/preview`,
    { mbid },
  )
  return data
}

export async function confirmAudioRecording(
  resourceId: number,
  input: AudioMetadataConfirmInput,
): Promise<AudioAlbumTrack> {
  const { data } = await client.post<AudioAlbumTrack>(
    `/library/audio/tracks/${resourceId}/scrape/confirm`,
    {
      mbid: input.mbid,
      confirmed: true,
      overwrite: input.overwrite ?? false,
    },
  )
  return data
}
