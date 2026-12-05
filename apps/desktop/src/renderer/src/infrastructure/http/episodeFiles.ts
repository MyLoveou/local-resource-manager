import client from './client'

export interface EpisodeFileVersion {
  fileId: number
  name: string
  path: string
  size?: number | null
  format?: string | null
  label?: string | null
  isDefault: boolean
  url?: string | null
}

const base = (resourceId: number, episodeId: number) =>
  `/library/resources/${resourceId}/episodes/${episodeId}/files`

export async function listEpisodeFiles(
  resourceId: number,
  episodeId: number,
): Promise<EpisodeFileVersion[]> {
  const { data } = await client.get<EpisodeFileVersion[]>(base(resourceId, episodeId))
  return data
}

export async function addEpisodeFile(
  resourceId: number,
  episodeId: number,
  fileId: number,
  label?: string,
): Promise<EpisodeFileVersion[]> {
  const { data } = await client.post<EpisodeFileVersion[]>(base(resourceId, episodeId), {
    file_id: fileId,
    label: label || null,
  })
  return data
}

export async function removeEpisodeFile(
  resourceId: number,
  episodeId: number,
  fileId: number,
): Promise<EpisodeFileVersion[]> {
  const { data } = await client.delete<EpisodeFileVersion[]>(
    `${base(resourceId, episodeId)}/${fileId}`,
  )
  return data
}

export async function setDefaultEpisodeFile(
  resourceId: number,
  episodeId: number,
  fileId: number,
): Promise<EpisodeFileVersion[]> {
  const { data } = await client.post<EpisodeFileVersion[]>(
    `${base(resourceId, episodeId)}/${fileId}/default`,
  )
  return data
}
