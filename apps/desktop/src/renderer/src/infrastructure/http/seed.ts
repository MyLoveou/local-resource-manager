/**
 * 空库示例种子（用户主动触发）：只写入库内资源，已有内容时后端返回 created=0。
 */
import client from './client'

export interface SeedDemoResult {
  /** 本次写入条数；库中已有内容时为 0 */
  created: number
  /** 写入后的资源总数（含隐私/回收站） */
  total: number
}

export async function seedDemoLibrary(): Promise<SeedDemoResult> {
  const { data } = await client.post<SeedDemoResult>('/library/seed/demo')
  return { created: data.created ?? 0, total: data.total ?? 0 }
}
