/**
 * 资源列表端点（infrastructure/http · 后端 /library/resources）
 */
import client from './client'
import { invalidateTags } from './vocab'
import type { ResourcePage, ResourcePageQuery, Resource } from '@/domain'
import type { components, paths } from '@/domain/api-schema'
import {
  resourceFromApi,
  resourcePageFromApi,
  type ApiResource,
  type ApiResourcePage,
} from './resourceWire'

const DETAIL_CACHE_LIMIT = 50
const detailCache = new Map<number, Resource>()

/** 监视导入修订号（后端 /library/watch-revision） */
export interface WatchRevision {
  revision: number
  type: string | null
}

/** 获取监视导入修订号：前端轮询，变化时刷新对应类型列表 */
export async function getWatchRevision(): Promise<WatchRevision> {
  const { data } = await client.get<WatchRevision>('/library/watch-revision')
  return data
}

export function invalidateResourceCache(resourceId?: number): void {
  if (resourceId === undefined) {
    detailCache.clear()
    return
  }
  detailCache.delete(resourceId)
}

export function rememberDetail(row: Resource): Resource {
  if (row.id === undefined) return row
  detailCache.set(row.id, row)
  if (detailCache.size > DETAIL_CACHE_LIMIT) {
    const oldest = detailCache.keys().next().value
    if (typeof oldest === 'number') detailCache.delete(oldest)
  }
  return row
}

/** 资源部分更新（与后端 ResourcePatch 对齐） */
export type ResourcePatch =
  paths['/library/resources/{resource_id}']['patch']['requestBody']['content']['application/json']

/** 分页获取资源 */
export async function getResources(
  query: ResourcePageQuery = {},
  signal?: AbortSignal,
): Promise<ResourcePage> {
  const { data } = await client.get<ApiResourcePage>('/library/resources', {
    params: query,
    signal,
  })
  return resourcePageFromApi(data)
}

export async function getResource(resourceId: number): Promise<Resource> {
  const cached = detailCache.get(resourceId)
  if (cached) return cached
  const { data } = await client.get<ApiResource>(`/library/resources/${resourceId}`)
  return rememberDetail(resourceFromApi(data))
}

export async function patchResource(resourceId: number, patch: ResourcePatch): Promise<Resource> {
  const { data } = await client.patch<ApiResource>(`/library/resources/${resourceId}`, patch)
  if (patch.tagNames !== undefined) invalidateTags()
  return rememberDetail(resourceFromApi(data))
}

export async function parseAvResource(resourceId: number): Promise<Resource> {
  const { data } = await client.post<ApiResource>(`/library/resources/${resourceId}/av-metadata`)
  return rememberDetail(resourceFromApi(data))
}

/** 批量本地识别 AV 番号：每批最多 200 个 id（与后端上限一致），逐条返回成功/失败原因。 */
export const AV_BATCH_LIMIT = 200

export async function recognizeAvBatch(ids: number[]): Promise<ResourceBatchResult> {
  const { data } = await client.post<components['schemas']['ResourceBatchResult']>(
    '/library/resources/av-metadata/batch',
    { ids } satisfies components['schemas']['AvMetadataBatchRequest'],
  )
  const result: ResourceBatchResult = { ok: data.ok ?? [], failed: data.failed ?? [] }
  for (const id of result.ok) invalidateResourceCache(id)
  return result
}

export async function postResourceCover(resourceId: number, path: string): Promise<Resource> {
  const { data } = await client.post<Resource>(`/library/resources/${resourceId}/cover`, { path })
  return rememberDetail(data)
}

export async function postResourceSubtitle(resourceId: number, path: string): Promise<Resource> {
  const { data } = await client.post<Resource>(`/library/resources/${resourceId}/subtitles`, {
    path,
  })
  return rememberDetail(data)
}

export async function postResourceTodo(resourceId: number, content: string): Promise<Resource> {
  const { data } = await client.post<Resource>(`/library/resources/${resourceId}/todos`, {
    content,
  })
  return rememberDetail(data)
}

export interface TodoPatch {
  content?: string
  done?: boolean
}

export async function patchResourceTodo(
  resourceId: number,
  todoId: number,
  patch: TodoPatch,
): Promise<Resource> {
  const { data } = await client.patch<Resource>(
    `/library/resources/${resourceId}/todos/${todoId}`,
    patch,
  )
  return rememberDetail(data)
}

export async function deleteResourceTodo(resourceId: number, todoId: number): Promise<Resource> {
  const { data } = await client.delete<Resource>(`/library/resources/${resourceId}/todos/${todoId}`)
  return rememberDetail(data)
}

export async function deleteResource(resourceId: number): Promise<Resource> {
  const { data } = await client.delete<Resource>(`/library/resources/${resourceId}`)
  return rememberDetail(data)
}

export async function restoreResource(resourceId: number): Promise<Resource> {
  const { data } = await client.post<Resource>(`/library/resources/${resourceId}/restore`)
  return rememberDetail(data)
}

export async function purgeResource(resourceId: number): Promise<{ ok: boolean }> {
  invalidateResourceCache(resourceId)
  const { data } = await client.post<{ ok: boolean }>(`/library/resources/${resourceId}/purge`)
  return data
}

type ResourceBatchRequest = components['schemas']['ResourceBatchRequest']
export type ResourceBatchAction = ResourceBatchRequest['action']
export type ResourceBatchFailedItem = components['schemas']['ResourceBatchFailedItem']
export type ResourceBatchResult = Required<components['schemas']['ResourceBatchResult']>

export async function batchResources(
  action: ResourceBatchAction,
  ids: number[],
  tagNames?: string[],
  categoryIds?: number[],
  characterIds?: number[],
  personIds?: number[],
): Promise<ResourceBatchResult> {
  const body: ResourceBatchRequest = {
    action,
    ids,
    ...(tagNames ? { tagNames } : {}),
    ...(categoryIds ? { categoryIds } : {}),
    ...(characterIds ? { characterIds } : {}),
    ...(personIds ? { personIds } : {}),
  }
  const { data } = await client.post<components['schemas']['ResourceBatchResult']>(
    '/library/resources/batch',
    body,
  )
  for (const id of ids) invalidateResourceCache(id)
  if (action === 'add_tags') invalidateTags()
  return { ok: data.ok ?? [], failed: data.failed ?? [] }
}
