/**
 * 合集端点（infrastructure/http · 后端 /library/collections）
 */
import client from './client'
import type { Collection, CollectionRule, Resource } from '@/domain'

export async function listCollections(): Promise<Collection[]> {
  const { data } = await client.get<{ items: Collection[] }>('/library/collections')
  return data.items
}

export async function getCollection(id: number): Promise<Collection> {
  const { data } = await client.get<Collection>(`/library/collections/${id}`)
  return data
}

export async function createCollection(body: {
  title: string
  description?: string
  rule?: CollectionRule
}): Promise<Collection> {
  const { data } = await client.post<Collection>('/library/collections', body)
  return data
}

export async function patchCollection(
  id: number,
  body: { title?: string; description?: string },
): Promise<Collection> {
  const { data } = await client.patch<Collection>(`/library/collections/${id}`, body)
  return data
}

export async function deleteCollection(id: number): Promise<void> {
  await client.delete(`/library/collections/${id}`)
}

export async function collectionMembers(id: number): Promise<Resource[]> {
  const { data } = await client.get<Resource[]>(`/library/collections/${id}/items`)
  return data
}

export async function addCollectionItem(id: number, resourceId: number): Promise<void> {
  await client.post(`/library/collections/${id}/items`, { resourceId })
}

export async function addCollectionItems(
  id: number,
  resourceIds: number[],
): Promise<{ added: number; skipped: number; missing: number }> {
  const { data } = await client.post<{ added: number; skipped: number; missing: number }>(
    `/library/collections/${id}/items/batch`,
    { resourceIds },
  )
  return data
}

const COLLECTION_ITEMS_BATCH_SIZE = 200

/** 拿到可写入的合集 id：已有 id 直接用，否则按标题新建。标题为空视为调用错误。 */
export async function ensureCollection(input: {
  id?: number | null
  title: string
}): Promise<number> {
  if (input.id != null) return input.id
  const title = input.title.trim()
  if (!title) throw new Error('collection title is required')
  const created = await createCollection({ title })
  return created.id
}

/**
 * 批量把资源加入合集（后端 /items/batch 语义），按 200 分片，汇总计数。
 * 分片之间顺序执行，避免把同一合集写乱。
 */
export async function addResourceIds(
  collectionId: number,
  ids: number[],
): Promise<{ added: number; skipped: number; missing: number }> {
  const result = { added: 0, skipped: 0, missing: 0 }
  for (let start = 0; start < ids.length; start += COLLECTION_ITEMS_BATCH_SIZE) {
    const part = await addCollectionItems(
      collectionId,
      ids.slice(start, start + COLLECTION_ITEMS_BATCH_SIZE),
    )
    result.added += part.added
    result.skipped += part.skipped
    result.missing += part.missing
  }
  return result
}

export async function removeCollectionItem(id: number, resourceId: number): Promise<void> {
  await client.delete(`/library/collections/${id}/items/${resourceId}`)
}

/** 批量从合集移除（资源本身保留），按 200 分片，返回移除数量。 */
export async function removeResourceIds(collectionId: number, ids: number[]): Promise<number> {
  let removed = 0
  for (let start = 0; start < ids.length; start += COLLECTION_ITEMS_BATCH_SIZE) {
    const { data } = await client.delete<{ removed: number }>(
      `/library/collections/${collectionId}/items/batch`,
      { data: { resourceIds: ids.slice(start, start + COLLECTION_ITEMS_BATCH_SIZE) } },
    )
    removed += data.removed
  }
  return removed
}

export async function moveCollectionItem(
  id: number,
  resourceId: number,
  direction: 'up' | 'down',
): Promise<void> {
  await client.post(`/library/collections/${id}/items/${resourceId}/move`, { direction })
}

export async function resourceCollections(resourceId: number): Promise<Collection[]> {
  const { data } = await client.get<{ items: Collection[] }>(
    `/library/resources/${resourceId}/collections`,
  )
  return data.items
}

/** 合集导出结果：全量文件（主文件 + 剧集 + 特典）的逐项计数 */
export interface CollectionExportResult {
  exported: number
  skipped: number
  targetDir: string
  total: number
  /** 目标已存在且大小一致→跳过（重复导出不产生第二份拷贝） */
  existing: number
  overwritten: number
  failed: number
  /** 取消后清理掉的本轮产物数 */
  cleaned: number
  cancelled: boolean
}

/** 导出进度：running 时前端画进度条并允许取消 */
export interface CollectionExportProgress {
  collectionId: number
  state: 'idle' | 'running' | 'done' | 'cancelled' | 'failed'
  total: number
  done: number
  percent: number
  running: boolean
  targetDir: string
  error: string | null
}

export async function exportCollection(
  id: number,
  targetDir: string,
): Promise<CollectionExportResult> {
  // 大合集逐个复制可能远超默认 10s 超时；进度与取消走单独端点
  const { data } = await client.post<CollectionExportResult>(
    `/library/collections/${id}/export`,
    { targetDir },
    { timeout: 0 },
  )
  return data
}

export async function collectionExportProgress(id: number): Promise<CollectionExportProgress> {
  const { data } = await client.get<CollectionExportProgress>(
    `/library/collections/${id}/export/progress`,
  )
  return data
}

export async function cancelCollectionExport(id: number): Promise<CollectionExportProgress> {
  const { data } = await client.post<CollectionExportProgress>(
    `/library/collections/${id}/export/cancel`,
  )
  return data
}
