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
import { isCollectionCard } from '@/domain/collection'
import type {
  ResourcePatch,
  TodoPatch,
  ResourceBatchAction,
  ResourceBatchResult,
} from '@/infrastructure/http/resources'

export async function collectTrashedIds(limit: number): Promise<number[]> {
  const ids: number[] = []
  let afterCreatedAt: string | undefined
  let afterId: number | undefined
  for (;;) {
    const page = await getResources({ status: 'trashed', limit, afterCreatedAt, afterId })
    const resources = page.items.filter((item): item is Resource => !isCollectionCard(item))
    ids.push(...resources.flatMap((item) => (item.id === undefined ? [] : [item.id])))
    if (!page.hasMore || resources.length === 0) return ids
    const last = resources.at(-1)
    afterCreatedAt = page.nextCreatedAt ?? last?.createdAt ?? undefined
    afterId = page.nextId ?? last?.id
    if (afterId === undefined) return ids
  }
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
