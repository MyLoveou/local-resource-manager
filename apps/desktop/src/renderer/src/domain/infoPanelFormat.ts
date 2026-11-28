/**
 * 信息栏的纯展示格式化：档案字段、体积、空值判断。
 */
export function infoboxText(value: unknown): string {
  if (value == null) return ''
  if (typeof value === 'string') return value
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  if (Array.isArray(value)) {
    return value
      .map((item) =>
        item && typeof item === 'object' && 'v' in item
          ? String((item as { v?: unknown }).v ?? '')
          : infoboxText(item),
      )
      .filter(Boolean)
      .join('、')
  }
  return ''
}

export function formatBytes(n: number | null | undefined): string {
  if (n == null || n <= 0) return '—'
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`
  return `${(n / (1024 * 1024)).toFixed(1)} MB`
}

/** 空值（''/占位 '—'）不展示：次要字段美观收敛 */
export function shown(text: string): boolean {
  const value = text.trim()
  return value !== '' && value !== '—'
}
