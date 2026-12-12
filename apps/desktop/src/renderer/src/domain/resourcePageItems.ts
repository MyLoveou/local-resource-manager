/**
 * 混排列表页合并：资源与合集共用一个列表，id 分属两个命名空间。
 */
import type { CollectionCardData } from './collection'
import type { Resource } from './resource'

export type PageItem = Resource | CollectionCardData

/**
 * 混排条目去重键。
 *
 * 资源 id 与合集 id 各自自增，混排列表里「资源 3」和「合集 3」是两个条目，
 * 只用 id 去重会误删其中一条。
 */
export function mixedItemKey(
  item: { id?: number; cardType?: string } | null | undefined,
): string | null {
  if (!item || item.id === undefined) return null
  return item.cardType === 'collection' ? `collection:${item.id}` : `resource:${item.id}`
}

/** 把一页条目并到已有列表尾部，按 (kind, id) 去重并保持原顺序。 */
export function appendUniqueItems(base: PageItem[], incoming: PageItem[]): PageItem[] {
  const merged = [...base]
  const seen = new Set(merged.map(mixedItemKey))
  for (const item of incoming) {
    const key = mixedItemKey(item)
    if (key === null || seen.has(key)) continue
    seen.add(key)
    merged.push(item)
  }
  return merged
}

/** 只保留 incoming 里已有列表还没有的条目（列表头软刷新用）。 */
export function newItemsOnly(base: PageItem[], incoming: PageItem[]): PageItem[] {
  const fresh = appendUniqueItems([], incoming)
  const known = new Set(base.map(mixedItemKey))
  return fresh.filter((item) => !known.has(mixedItemKey(item)))
}
