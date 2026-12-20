/**
 * AV 批量番号识别的纯逻辑：id 分片与结果汇总（不依赖 Vue/DOM，便于单测）。
 */

export interface AvBatchFailedItem {
  id: number
  message: string
}

export interface AvBatchResultLike {
  ok: number[]
  failed: AvBatchFailedItem[]
}

export interface AvBatchFailureGroup {
  /** 后端返回的失败原因（中文文案原样展示） */
  message: string
  count: number
}

export interface AvBatchSummary {
  ok: number
  failed: number
  /** 失败原因按条数降序聚合；条数相同按文案排序，保证展示稳定 */
  reasons: AvBatchFailureGroup[]
}

const UNKNOWN_REASON = 'unknown'

/** 把选中的 id 切成后端允许的批次（每批最多 size 个，默认 200）。 */
export function chunkAvBatchIds(ids: readonly number[], size = 200): number[][] {
  if (!Number.isInteger(size) || size <= 0) {
    throw new RangeError('batch size must be a positive integer')
  }
  const chunks: number[][] = []
  for (let index = 0; index < ids.length; index += size) {
    chunks.push(ids.slice(index, index + size))
  }
  return chunks
}

/** 汇总批量识别结果：成功/失败计数 + 失败原因分组（空原因归为 unknown，不静默丢弃）。 */
export function summarizeAvBatchResult(result: AvBatchResultLike): AvBatchSummary {
  const counts = new Map<string, number>()
  for (const item of result.failed) {
    const message = String(item.message ?? '').trim() || UNKNOWN_REASON
    counts.set(message, (counts.get(message) ?? 0) + 1)
  }
  const reasons = [...counts.entries()]
    .map(([message, count]) => ({ message, count }))
    .sort((a, b) => b.count - a.count || a.message.localeCompare(b.message))
  return { ok: result.ok.length, failed: result.failed.length, reasons }
}

/**
 * 失败原因明细文本：最多展示 limit 类，其余用「+N 类」收尾。
 * 例如：未从标题中识别出番号 ×2；该资源不是 AV ×1
 */
export function formatAvBatchFailureReasons(
  reasons: readonly AvBatchFailureGroup[],
  limit = 3,
): string {
  if (reasons.length === 0) return ''
  const shown = reasons.slice(0, Math.max(1, limit)).map((item) => `${item.message} ×${item.count}`)
  if (reasons.length > Math.max(1, limit)) shown.push(`+${reasons.length - Math.max(1, limit)} 类`)
  return shown.join('；')
}
