import client from './client'

export interface PhotoBurstItem {
  id: number
  title: string
  thumbUrl: string | null
  width: number | null
  height: number | null
  takenAt: string
}

export interface PhotoBurstGroup {
  burstId: string
  takenAt: string
  count: number
  items: PhotoBurstItem[]
}

export async function listPhotoBursts(params: {
  dateFrom?: string
  dateTo?: string
  limit?: number
}): Promise<PhotoBurstGroup[]> {
  const response = await client.get<{ groups: PhotoBurstGroup[] }>('/library/photos/bursts', {
    params,
  })
  return response.data.groups
}
