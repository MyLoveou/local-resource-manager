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
}

export interface PhotoBackfillResult {
  scanned: number
  takenAtUpdated: number
  gpsUpdated: number
  skipped: number
  failed: number
}
