/**
 * 分类树节点（后端 /library/categories 契约，直接复用 OpenAPI 生成类型）。
 * 前后端字段一致；本文件只提供展平/查找工具。
 */
import type { components } from './api-schema'

export type CategoryNode = components['schemas']['CategoryNode']

export function flattenCategoryTree(nodes: CategoryNode[]): CategoryNode[] {
  const out: CategoryNode[] = []
  const walk = (items: CategoryNode[]): void => {
    for (const item of items) {
      out.push(item)
      if (item.children?.length) walk(item.children)
    }
  }
  walk(nodes)
  return out
}

export function findCategory(nodes: CategoryNode[], id: number | null): CategoryNode | null {
  if (id === null) return null
  return flattenCategoryTree(nodes).find((node) => node.id === id) ?? null
}

export function categoryPath(nodes: CategoryNode[], id: number | null): CategoryNode[] {
  if (id === null) return []
  const byId = new Map(flattenCategoryTree(nodes).map((node) => [node.id, node]))
  const path: CategoryNode[] = []
  let current = byId.get(id)
  while (current) {
    path.unshift(current)
    current = current.parentId == null ? undefined : byId.get(current.parentId)
  }
  return path
}
