/** 照片时间线（后端 /library/photos） */

export function photoDayMessage(date: string | null, count: number) {
  return date === null
    ? { key: 'hardcodedCImageCount' /* i18n: {count} 张 */, values: { count } }
    : { key: 'photoTimelineDayCount' /* i18n: {date} · {count} 张 */, values: { date, count } }
}

export interface PhotoTile {
  id: number
  title: string
  kind: 'image' | 'video'
  width?: number | null
  height?: number | null
  duration?: number | null
  thumbnailPath?: string | null
  takenAt?: string | null
  lat?: number | null
  lng?: number | null
}

export interface PhotoTimelineDay {
  date: string
  count: number
  photos: PhotoTile[]
}

export interface PhotoTimeline {
  days: PhotoTimelineDay[]
  unknownCount: number
  unknownPhotos: PhotoTile[]
  total: number
  /** 分页窗口：是否还有下一页（旧后端/全量请求缺省 false）。 */
  hasMore?: boolean
  /** 下一页 keyset 游标；hasMore 为 false 时缺省。 */
  nextCursor?: string | null
}

export interface PhotoBackfillResult {
  scanned: number
  takenAtUpdated: number
  gpsUpdated: number
  skipped: number
  failed: number
}
