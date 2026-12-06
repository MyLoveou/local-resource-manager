/**
 * 合集类型（与后端 /library/collections 契约对齐）
 */

import type { ResourceType } from './resource'

export type CollectionRuleSort = 'createdAt' | 'title' | 'updatedAt'

export interface CollectionRule {
  q?: string | null
  type?: ResourceType | null
  tagIds: number[]
  categoryIds: number[]
  sort: CollectionRuleSort
}

/** 全库混排里的合集卡 */
export interface CollectionCardData {
  cardType: 'collection'
  id: number
  title: string
  memberCount: number
  updatedAt?: string | null
  thumbnailPath?: string | null
  previewThumbnails?: string[]
}

/** 合集 */
export interface Collection {
  id: number
  title: string
  description?: string | null
  rule?: CollectionRule | null
  memberCount: number
  previewThumbnails?: string[]
  createdAt?: string | null
  updatedAt?: string | null
}

/** 判别混排条目是否为合集卡 */
export function isCollectionCard(item: unknown): item is CollectionCardData {
  return (
    !!item && typeof item === 'object' && (item as { cardType?: unknown }).cardType === 'collection'
  )
}
