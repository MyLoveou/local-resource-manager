/**
 * 导入任务（infrastructure/http · /library/imports）
 */
import client from './client'
import type { components } from '@/domain/api-schema'
import { SourceKind } from '@/domain'

export type ImportSourceKind = SourceKind

export type ImportCreate = components['schemas']['ImportCreate']
export type ImportJobCreated = components['schemas']['ImportJobCreated']
export type ImportJob = components['schemas']['ImportJob']

export async function createImport(body: ImportCreate): Promise<ImportJobCreated> {
  const { data } = await client.post<ImportJobCreated>('/library/imports', body)
  return data
}

export async function getImportJob(jobId: string): Promise<ImportJob> {
  const { data } = await client.get<ImportJob>(`/library/imports/${jobId}`)
  return data
}

export type PreviewEpisode = components['schemas']['PreviewEpisodeOut']
export type PreviewExtra = components['schemas']['PreviewExtraOut']
export type PreviewIgnored = { file: string; reason: string }
export type FileAssignment = components['schemas']['FileAssignment']
type WirePreview = components['schemas']['ImportPreviewOut']
export type PreviewSeason = Omit<components['schemas']['PreviewSeasonOut'], 'episodes'> & {
  episodes: PreviewEpisode[]
}
export type ImportPreview = Omit<
  WirePreview,
  'details' | 'duplicates' | 'seasons' | 'extras' | 'ignored'
> & {
  details: string[]
  duplicates: string[]
  ignored: PreviewIgnored[]
  seasons: PreviewSeason[]
  extras: PreviewExtra[]
}

export async function previewImport(
  body: components['schemas']['ImportPreviewIn'],
): Promise<ImportPreview> {
  const { data } = await client.post<WirePreview>('/library/imports/preview', body, { timeout: 0 })
  return normalizePreview(data)
}

export async function reviseImport(
  draftId: string,
  files: FileAssignment[],
): Promise<ImportPreview> {
  const { data } = await client.post<WirePreview>(
    `/library/imports/preview/${draftId}`,
    { files },
    { timeout: 0 },
  )
  return normalizePreview(data)
}

function normalizePreview(data: WirePreview): ImportPreview {
  const wire = data as WirePreview & { ignored?: PreviewIgnored[] }
  return {
    ...wire,
    details: wire.details ?? [],
    duplicates: wire.duplicates ?? [],
    ignored: wire.ignored ?? [],
    seasons: (wire.seasons ?? []).map((season) => ({ ...season, episodes: season.episodes ?? [] })),
    extras: wire.extras ?? [],
  }
}
