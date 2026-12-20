/** 视频列表的高级媒资筛选（表单值持久化，查询时换算单位）。 */
export type MediaFilter = {
  codec: string
  audioCodec: string
  audioLanguage: string
  minWidth: string
  maxWidth: string
  minHeight: string
  maxHeight: string
  /** 分钟，查询时换算为秒 */
  minDuration: string
  maxDuration: string
  /** Mbps，查询时换算为 bps */
  minBitrate: string
  maxBitrate: string
  minFps: string
  maxFps: string
}

const TEXT_KEYS = ['codec', 'audioCodec', 'audioLanguage'] as const
const NUMBER_KEYS = [
  'minWidth',
  'maxWidth',
  'minHeight',
  'maxHeight',
  'minDuration',
  'maxDuration',
  'minBitrate',
  'maxBitrate',
  'minFps',
  'maxFps',
] as const

export function emptyMediaFilter(): MediaFilter {
  return {
    codec: '',
    audioCodec: '',
    audioLanguage: '',
    minWidth: '',
    maxWidth: '',
    minHeight: '',
    maxHeight: '',
    minDuration: '',
    maxDuration: '',
    minBitrate: '',
    maxBitrate: '',
    minFps: '',
    maxFps: '',
  }
}

/** 持久化数据可能来自旧版本，补齐缺失字段。 */
export function normalizeMediaFilter(value: Partial<MediaFilter> | undefined | null): MediaFilter {
  if (value && [...TEXT_KEYS, ...NUMBER_KEYS].every((key) => typeof value[key] === 'string')) {
    return value as MediaFilter
  }
  const base = emptyMediaFilter()
  if (!value) return base
  for (const key of TEXT_KEYS) {
    const current = value[key]
    if (typeof current === 'string') base[key] = current
  }
  for (const key of NUMBER_KEYS) {
    const current = value[key]
    if (typeof current === 'string') base[key] = current
  }
  return base
}

export function hasActiveMediaFilters(value: MediaFilter): boolean {
  return countActiveMediaFilters(value) > 0
}

export function countActiveMediaFilters(value: MediaFilter): number {
  return [...TEXT_KEYS, ...NUMBER_KEYS].filter((key) => value[key].trim() !== '').length
}

function numberOrUndefined(value: string): number | undefined {
  const text = value.trim()
  if (!text) return undefined
  const parsed = Number(text)
  return Number.isFinite(parsed) && parsed >= 0 ? parsed : undefined
}

/** 只返回有值的查询参数；时长分钟→秒、码率 Mbps→bps。 */
export function mediaFilterParams(value: MediaFilter): Record<string, string | number> {
  const params: Record<string, string | number> = {}
  for (const key of TEXT_KEYS) {
    const text = value[key].trim()
    if (text) params[key] = text
  }
  for (const key of [
    'minWidth',
    'maxWidth',
    'minHeight',
    'maxHeight',
    'minFps',
    'maxFps',
  ] as const) {
    const parsed = numberOrUndefined(value[key])
    if (parsed !== undefined) params[key] = parsed
  }
  for (const key of ['minDuration', 'maxDuration'] as const) {
    const parsed = numberOrUndefined(value[key])
    if (parsed !== undefined) params[key] = Math.round(parsed * 60)
  }
  for (const key of ['minBitrate', 'maxBitrate'] as const) {
    const parsed = numberOrUndefined(value[key])
    if (parsed !== undefined) params[key] = Math.round(parsed * 1_000_000)
  }
  return params
}
