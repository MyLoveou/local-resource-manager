/**
 * 城市最近邻索引（纯逻辑，可单测）。
 *
 * city-timezones 有约 7,300 个城市，地图"城市视图"曾对每个 GPS 点全量线性扫描。
 * 这里按经纬网格分桶；查询从所在格向外逐圈扩张，用"到已搜索块外最近距离"
 * 作为下界提前停止。结果与旧的全量扫描完全一致（同距离取数据源中靠前者）。
 */

export interface CityRecord {
  city: string
  province: string
  country: string
  iso2: string
  lat: number
  lng: number
}

export interface CityIndex {
  /** 数据源中经纬度有效（有限数值）的城市条数 */
  readonly size: number
  /** 最近城市；空索引或非有限坐标返回 null（与旧线性扫描一致） */
  nearest(lat: number, lng: number): CityRecord | null
}

/**
 * 网格边长（度）。8° 下平均每格不到 1 个城市、密集都市圈每格上百个：
 * 实测比 1° 更平衡（海洋/荒野少扫大量空网格，城市附近仍只需查中心格）。
 */
const CELL_SIZE = 8
const LAT_ORIGIN = -90
const LNG_ORIGIN = -180
/** 高纬地区经度方向被压得极扁，逐圈扩张不划算，改用线性扫描（结果相同） */
const POLE_FALLBACK_SCALE = 0.05

interface CellEntry {
  city: CityRecord
  /** 在原始数据源中的下标；距离相同时取下标小者，复刻旧扫描的"先到先得" */
  order: number
}

interface CellRange {
  minLat: number
  maxLat: number
  minLng: number
  maxLng: number
}

function latCellOf(lat: number, cellSize: number): number {
  return Math.floor((lat - LAT_ORIGIN) / cellSize)
}

function lngCellOf(lng: number, cellSize: number): number {
  return Math.floor((lng - LNG_ORIGIN) / cellSize)
}

function cellKey(latCell: number, lngCell: number): string {
  return `${latCell},${lngCell}`
}

/**
 * 旧实现（全量线性扫描）的等价复刻：用于越界/极区坐标兜底、等价性测试与基准对照。
 * 距离是等距圆柱近似下的平方距离（经度按 cos(lat) 缩放，不做大圆修正）。
 */
export function nearestCityLinear(
  cities: readonly CityRecord[],
  lat: number,
  lng: number,
): CityRecord | null {
  if (!cities.length) return null
  const cosLat = Math.cos((lat * Math.PI) / 180)
  let best: CityRecord | null = null
  let bestDistance = Number.POSITIVE_INFINITY
  for (const city of cities) {
    const dLat = lat - city.lat
    const dLng = (lng - city.lng) * cosLat
    const distance = dLat * dLat + dLng * dLng
    if (distance < bestDistance) {
      bestDistance = distance
      best = city
    }
  }
  return best
}

/** cellSizeDeg 默认 8°，仅供基准/调参覆盖 */
export function createCityIndex(cities: readonly CityRecord[], cellSizeDeg = CELL_SIZE): CityIndex {
  const cellSize = Number.isFinite(cellSizeDeg) && cellSizeDeg > 0 ? cellSizeDeg : CELL_SIZE
  const cells = new Map<string, CellEntry[]>()
  const range: CellRange = {
    minLat: Number.POSITIVE_INFINITY,
    maxLat: Number.NEGATIVE_INFINITY,
    minLng: Number.POSITIVE_INFINITY,
    maxLng: Number.NEGATIVE_INFINITY,
  }
  let size = 0
  for (let order = 0; order < cities.length; order += 1) {
    const city = cities[order]
    if (!Number.isFinite(city.lat) || !Number.isFinite(city.lng)) continue
    const latCell = latCellOf(city.lat, cellSize)
    const lngCell = lngCellOf(city.lng, cellSize)
    const key = cellKey(latCell, lngCell)
    const bucket = cells.get(key)
    const entry: CellEntry = { city, order }
    if (bucket) bucket.push(entry)
    else cells.set(key, [entry])
    if (latCell < range.minLat) range.minLat = latCell
    if (latCell > range.maxLat) range.maxLat = latCell
    if (lngCell < range.minLng) range.minLng = lngCell
    if (lngCell > range.maxLng) range.maxLng = lngCell
    size += 1
  }
  const hasCities = size > 0
  return {
    size,
    nearest(lat: number, lng: number): CityRecord | null {
      if (!hasCities || !Number.isFinite(lat) || !Number.isFinite(lng)) return null
      // 越界坐标或极区：旧扫描本来就很便宜/行为特殊，直接走参照实现保证等价
      if (lat < -90 || lat > 90 || lng < -180 || lng > 180) {
        return nearestCityLinear(cities, lat, lng)
      }
      const cosLat = Math.cos((lat * Math.PI) / 180)
      const lngScale = Math.abs(cosLat)
      if (lngScale < POLE_FALLBACK_SCALE) return nearestCityLinear(cities, lat, lng)
      const latCell = latCellOf(lat, cellSize)
      const lngCell = lngCellOf(lng, cellSize)
      let best: CityRecord | null = null
      let bestOrder = Number.POSITIVE_INFINITY
      let bestDistance = Number.POSITIVE_INFINITY
      for (let radius = 0; ; radius += 1) {
        // 半径 radius 的方环：radius=0 只有中心格，之后每圈补一圈边
        for (let latOffset = -radius; latOffset <= radius; latOffset += 1) {
          const onLatEdge = Math.abs(latOffset) === radius
          for (let lngOffset = -radius; lngOffset <= radius; lngOffset += 1) {
            if (!onLatEdge && Math.abs(lngOffset) !== radius) continue
            const bucket = cells.get(cellKey(latCell + latOffset, lngCell + lngOffset))
            if (!bucket) continue
            for (const entry of bucket) {
              const dLat = lat - entry.city.lat
              const dLng = (lng - entry.city.lng) * cosLat
              const distance = dLat * dLat + dLng * dLng
              // 与旧扫描一致：只有严格更近才替换（同距离保留先出现者）
              if (
                distance < bestDistance ||
                (best !== null && distance === bestDistance && entry.order < bestOrder)
              ) {
                bestDistance = distance
                bestOrder = entry.order
                best = entry.city
              }
            }
          }
        }
        // 已搜索完以查询格为中心、半径 radius 的整块方格。块外任何城市与查询点的
        // 距离都不小于"查询点到块边界的最近距离"，故最优解比它还近时可以停止扩张。
        const latMin = LAT_ORIGIN + (latCell - radius) * cellSize
        const latMax = LAT_ORIGIN + (latCell + radius + 1) * cellSize
        const lngMin = LNG_ORIGIN + (lngCell - radius) * cellSize
        const lngMax = LNG_ORIGIN + (lngCell + radius + 1) * cellSize
        const clearance = Math.min(
          Math.max(0, lat - latMin),
          Math.max(0, latMax - lat),
          Math.max(0, (lng - lngMin) * lngScale),
          Math.max(0, (lngMax - lng) * lngScale),
        )
        if (best !== null && bestDistance <= clearance * clearance) return best
        // 兜底：已覆盖数据源里所有有城市的格子（例如距离平方溢出成 Infinity 时）
        if (
          latCell - radius <= range.minLat &&
          latCell + radius >= range.maxLat &&
          lngCell - radius <= range.minLng &&
          lngCell + radius >= range.maxLng
        ) {
          return best
        }
      }
    },
  }
}
