/** AV 磁力链接草稿：一行一条；空白忽略、去重并保留输入顺序。 */
export function normalizeMagnetLines(text: string): string[] {
  const result: string[] = []
  for (const raw of text.split(/\r?\n/u)) {
    const line = raw.trim()
    if (line && !result.includes(line)) result.push(line)
  }
  return result
}

/** 从 Resource.extra 读取历史保存的多条磁力（兼容缺失/非数组）。 */
export function magnetsFromExtra(extra: Record<string, unknown> | undefined): string[] {
  const raw = extra?.magnets
  if (!Array.isArray(raw)) return []
  return normalizeMagnetLines(
    raw.filter((item): item is string => typeof item === 'string').join('\n'),
  )
}
