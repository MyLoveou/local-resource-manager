import type L from 'leaflet'

export type ViewportBounds = {
  minLat: number
  maxLat: number
  minLng: number
  maxLng: number
}

/** 整世界视野（经度跨度 ≥ 360°）的判定阈值。 */
const WORLD_SPAN = 359.999

/**
 * Leaflet 当前视口 → 后端 `minLat/maxLat/minLng/maxLng`。
 *
 * 经度在 Web Mercator 下可能越过 ±180，这里归一化到 [-180, 180]；
 * 整世界视野直接取全球经度，避免把跨 360° 的范围传成无效区间。
 * 视口无效时返回 null（调用方应跳过本次视口请求，保留旧点集）。
 */
export function viewportBounds(map: L.Map): ViewportBounds | null {
  const bounds = map.getBounds()
  if (!bounds.isValid()) return null
  let west = bounds.getWest()
  let east = bounds.getEast()
  if (east - west >= WORLD_SPAN) {
    west = -180
    east = 180
  } else {
    west = Math.max(-180, west)
    east = Math.min(180, east)
    if (east <= west) return null
  }
  const minLat = Math.max(-90, bounds.getSouth())
  const maxLat = Math.min(90, bounds.getNorth())
  if (!Number.isFinite(minLat) || !Number.isFinite(maxLat) || minLat > maxLat) return null
  return { minLat, maxLat, minLng: west, maxLng: east }
}

/** 供 `getPhotoTimeline` 展开；无有效视口时返回空对象（后端不传即不过滤）。 */
export function viewportQuery(bounds: ViewportBounds | null | undefined): Partial<ViewportBounds> {
  return bounds ? { ...bounds } : {}
}
