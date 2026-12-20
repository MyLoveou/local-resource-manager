/**
 * 批量操作结果归纳：把后端 `failed[]`（id + 原因码）整理成可展示的失败明细。
 *
 * 纯函数，不依赖 Vue / i18n：ResourceBrowser 负责按当前语言渲染 reason，
 * 单测直接锁住截断、聚合与排序规则。
 */

export interface BatchFailureEntry {
  id: number
  message: string
}

export interface BatchFailureDetail {
  id: number
  reason: string
  /** 当前列表里能找到的标题；跨页全选拿不到时为 undefined */
  title?: string
}

export interface BatchFailureGroup {
  reason: string
  count: number
}

export interface BatchFailureReport {
  /** 前 N 条逐条展示的失败（带可选标题） */
  shown: BatchFailureDetail[]
  /** 未逐条展示的失败数 */
  omitted: number
  /** 未逐条展示的失败按原因聚合：数量降序，同数量按原因字典序 */
  groups: BatchFailureGroup[]
}

export const BATCH_FAILURE_DETAIL_LIMIT = 3

function reasonOf(message: string): string {
  return message.trim() || 'unknown error'
}

/** 同一 id 只保留首次失败；前 limit 条逐条展示，其余按原因聚合。 */
export function buildBatchFailureReport(
  failed: readonly BatchFailureEntry[],
  titleFor: (id: number) => string | undefined = () => undefined,
  limit: number = BATCH_FAILURE_DETAIL_LIMIT,
): BatchFailureReport {
  const unique: BatchFailureEntry[] = []
  const seen = new Set<number>()
  for (const item of failed) {
    if (seen.has(item.id)) continue
    seen.add(item.id)
    unique.push(item)
  }
  const safeLimit = Number.isFinite(limit)
    ? Math.max(0, Math.floor(limit))
    : BATCH_FAILURE_DETAIL_LIMIT
  const shownCount = Math.min(safeLimit, unique.length)
  const shown: BatchFailureDetail[] = unique.slice(0, shownCount).map((item) => {
    const title = titleFor(item.id)?.trim()
    return { id: item.id, reason: reasonOf(item.message), ...(title ? { title } : {}) }
  })
  const counts = new Map<string, number>()
  for (const item of unique.slice(shownCount)) {
    const reason = reasonOf(item.message)
    counts.set(reason, (counts.get(reason) ?? 0) + 1)
  }
  const groups = [...counts.entries()]
    .map(([reason, count]) => ({ reason, count }))
    .sort((a, b) => b.count - a.count || a.reason.localeCompare(b.reason))
  return { shown, omitted: unique.length - shownCount, groups }
}
