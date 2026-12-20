/**
 * 信息栏的纯展示格式化：档案字段、体积、空值判断。
 */
export { formatBytes } from './format.ts'

// 来源档案的原始字段名，对应信息栏已单独展示的字段。
const INFOBOX_SUMMARY_KEYS = new Set(['中文名', '话数'])

export function catalogInfoboxRows(rows: readonly Record<string, unknown>[] = []) {
  const displayRows: { key: string; text: string }[] = []
  for (const row of rows) {
    const key = String(row.key ?? '')
    if (!key || INFOBOX_SUMMARY_KEYS.has(key)) continue
    const text = infoboxText(row.value)
    if (!text) continue
    displayRows.push({ key, text })
    if (displayRows.length >= 8) break
  }
  return displayRows
}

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

/** 空值（''/占位 '—'）不展示：次要字段美观收敛 */
export function shown(text: string): boolean {
  const value = text.trim()
  return value !== '' && value !== '—'
}
