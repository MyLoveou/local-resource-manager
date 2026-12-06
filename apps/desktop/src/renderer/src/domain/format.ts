/** 展示层统一格式化：体积、时长。所有界面共用这一份，避免各写一套。 */

const BYTE_UNITS = ['B', 'KB', 'MB', 'GB', 'TB'] as const

export function formatBytes(value?: number | null): string {
  if (value == null) return '—'
  if (value <= 0) return '0 B'
  let size = value
  let index = 0
  while (size >= 1024 && index < BYTE_UNITS.length - 1) {
    size /= 1024
    index += 1
  }
  const text = index === 0 || size >= 100 ? size.toFixed(0) : size.toFixed(1)
  return `${text} ${BYTE_UNITS[index]}`
}

export function formatDuration(seconds?: number | null): string {
  if (seconds == null || seconds < 0 || Number.isNaN(seconds)) return '—'
  const total = Math.round(seconds)
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const rest = total % 60
  if (hours > 0)
    return `${hours}:${String(minutes).padStart(2, '0')}:${String(rest).padStart(2, '0')}`
  return `${minutes}:${String(rest).padStart(2, '0')}`
}
