/**
 * 时间线端点（infrastructure/http → 后端 /library/photos）
 */
import client from './client'
import type { CategoryRule, PhotoBackfillResult, PhotoTimeline, TimelineScope } from '@/domain'

export async function getPhotoTimeline(params: {
  scope: TimelineScope
  includeAll?: boolean
  year?: number
  month?: number
  imageRule?: CategoryRule
  videoRule?: CategoryRule
  tagIds?: number[]
  dateFrom?: string | null
  dateTo?: string | null
  includeUntimed?: boolean
  mapVisible?: boolean
  mapOnly?: boolean
  /** 地图视口过滤：四者齐全时后端只返回 primary 坐标落在视口内的资源。 */
  minLat?: number
  maxLat?: number
  minLng?: number
  maxLng?: number
  characterIds?: number[]
  personIds?: number[]
  type?: 'image' | 'video'
  categoryIds?: number[]
  /** keyset 分页：只取一页，响应带 hasMore/nextCursor；不传则返回全量（兼容旧契约）。 */
  limit?: number
  cursor?: string | null
}): Promise<PhotoTimeline> {
  const { data } = await client.get<PhotoTimeline>('/library/photos/timeline', {
    params: {
      scope: params.scope,
      type: params.type,
      includeAll: params.includeAll,
      year: params.year,
      month: params.month,
      imageCategoryIds: params.imageRule?.include,
      videoCategoryIds: params.videoRule?.include,
      imageExcludeCategoryIds: params.imageRule?.exclude,
      videoExcludeCategoryIds: params.videoRule?.exclude,
      categoryIds: params.categoryIds,
      tagIds: params.tagIds,
      dateFrom: params.dateFrom,
      dateTo: params.dateTo,
      includeUntimed: params.includeUntimed,
      mapVisible: params.mapVisible,
      mapOnly: params.mapOnly,
      minLat: params.minLat,
      maxLat: params.maxLat,
      minLng: params.minLng,
      maxLng: params.maxLng,
      characterIds: params.characterIds,
      personIds: params.personIds,
      limit: params.limit,
      cursor: params.cursor,
    },
  })
  return data
}

export async function backfillPhotos(): Promise<PhotoBackfillResult> {
  const { data } = await client.post<PhotoBackfillResult>('/library/photos/backfill')
  return data
}

export async function backfillThumbnails(force = false): Promise<{
  scanned: number
  repaired: number
  skipped: number
  failed: number
}> {
  const { data } = await client.post('/library/photos/backfill-thumbnails', null, {
    params: { force },
  })
  return data
}

export async function rebuildThumbnail(resourceId: number): Promise<{
  scanned: number
  repaired: number
  skipped: number
  failed: number
}> {
  const { data } = await client.post(`/library/photos/${resourceId}/thumbnail/rebuild`)
  return data
}
