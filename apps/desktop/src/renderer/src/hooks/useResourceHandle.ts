import {
  getResources,
  patchResource as patchResourceApi,
  postResourceCover as postCoverApi,
  postResourceSubtitle as postSubtitleApi,
  postResourceTodo as postTodoApi,
  patchResourceTodo as patchTodoApi,
  deleteResourceTodo as deleteTodoApi,
  deleteResource as deleteResourceApi,
  restoreResource as restoreResourceApi,
  purgeResource as purgeResourceApi,
  batchResources as batchResourcesApi,
} from '@/infrastructure/http'
import type { Resource } from '@/domain'
import type { ResourcePageQuery } from '@/domain/resource'
import { isCollectionCard } from '@/domain/collection'
import type {
  ResourcePatch,
  TodoPatch,
  ResourceBatchAction,
  ResourceBatchResult,
} from '@/infrastructure/http/resources'

/** 按游标翻页收集资源 id；回收站与隐私库的「全选」都走这里。 */
async function collectIds(filters: ResourcePageQuery): Promise<number[]> {
  const ids: number[] = []
  let afterCreatedAt: string | undefined
  let afterId: number | undefined
  for (;;) {
    const page = await getResources({ ...filters, afterCreatedAt, afterId })
    const resources = page.items.filter((item): item is Resource => !isCollectionCard(item))
    ids.push(...resources.flatMap((item) => (item.id === undefined ? [] : [item.id])))
    if (!page.hasMore || resources.length === 0) return ids
    const last = resources.at(-1)
    afterCreatedAt = page.nextCreatedAt ?? last?.createdAt ?? undefined
    afterId = page.nextId ?? last?.id
    if (afterId === undefined) return ids
  }
}

export function collectTrashedIds(limit: number): Promise<number[]> {
  return collectIds({ status: 'trashed', limit })
}

/** 隐私库内「全选」：只收集已隐藏且仍在库中的资源。 */
export function collectPrivateIds(limit: number): Promise<number[]> {
  return collectIds({ private: true, status: 'active', limit })
}

export function useResourceHandle() {
  const patchResource = (resourceId: number, patch: ResourcePatch): Promise<Resource> => {
    return patchResourceApi(resourceId, patch)
  }

  const replaceCover = (resourceId: number, path: string): Promise<Resource> => {
    return postCoverApi(resourceId, path)
  }

  const addSubtitle = (resourceId: number, path: string): Promise<Resource> => {
    return postSubtitleApi(resourceId, path)
  }

  const addTodo = (resourceId: number, content: string): Promise<Resource> => {
    return postTodoApi(resourceId, content)
  }

  const patchTodo = (resourceId: number, todoId: number, patch: TodoPatch): Promise<Resource> => {
    return patchTodoApi(resourceId, todoId, patch)
  }

  const removeTodo = (resourceId: number, todoId: number): Promise<Resource> => {
    return deleteTodoApi(resourceId, todoId)
  }

  const deleteResource = (resourceId: number): Promise<Resource> => {
    return deleteResourceApi(resourceId)
  }

  const restoreResource = (resourceId: number): Promise<Resource> => {
    return restoreResourceApi(resourceId)
  }

  const purgeResource = (resourceId: number): Promise<{ ok: boolean }> => {
    return purgeResourceApi(resourceId)
  }

  const batchResources = (
    action: ResourceBatchAction,
    ids: number[],
    tagNames?: string[],
    categoryIds?: number[],
    characterIds?: number[],
    personIds?: number[],
  ): Promise<ResourceBatchResult> => {
    return batchResourcesApi(action, ids, tagNames, categoryIds, characterIds, personIds)
  }

  return {
    patchResource,
    replaceCover,
    addSubtitle,
    addTodo,
    patchTodo,
    removeTodo,
    deleteResource,
    restoreResource,
    purgeResource,
    batchResources,
  }
}
