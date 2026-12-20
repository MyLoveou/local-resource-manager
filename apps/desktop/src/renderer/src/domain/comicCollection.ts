/** 合集连续阅读（纯函数）：只取漫画成员、保持成员顺序、计算下一本。 */

export interface CollectionComicMember {
  id?: number | null
  type: string
  title?: string | null
}

export interface CollectionComicEntry {
  id: number
  title: string
}

export function collectionComics(
  members: readonly CollectionComicMember[],
): CollectionComicEntry[] {
  const seen = new Set<number>()
  const entries: CollectionComicEntry[] = []
  for (const member of members) {
    if (member.type !== 'comic' || typeof member.id !== 'number' || seen.has(member.id)) continue
    seen.add(member.id)
    entries.push({ id: member.id, title: member.title?.trim() || `#${member.id}` })
  }
  return entries
}

export function comicIndex(entries: readonly CollectionComicEntry[], currentId: number): number {
  return entries.findIndex((entry) => entry.id === currentId)
}

export function nextComic(
  entries: readonly CollectionComicEntry[],
  currentId: number,
): CollectionComicEntry | null {
  const index = comicIndex(entries, currentId)
  return index >= 0 && index + 1 < entries.length ? entries[index + 1] : null
}
