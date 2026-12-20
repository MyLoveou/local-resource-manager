/** 漫画阅读深度（纯函数）：章节按卷分组、卷封面推导、笔记归一。 */

export interface ReadingChapter {
  id: number
  title: string
  startPage: number
  endPage: number
  volume?: number | null
}

export interface ReadingVolumeCover {
  volume: number
  page: number
  fileId: number
  explicit: boolean
}

export interface ComicVolumeGroup {
  volume: number | null
  cover: ReadingVolumeCover | null
  chapters: ReadingChapter[]
}

export interface ReadingPageRef {
  index: number
  fileId: number
}

/** 章节按卷号升序分组；没有卷号的章节排在最后单独一组。 */
export function groupChaptersByVolume(
  chapters: readonly ReadingChapter[],
  covers: readonly ReadingVolumeCover[],
): ComicVolumeGroup[] {
  const coverByVolume = new Map(covers.map((cover) => [cover.volume, cover]))
  const groups = new Map<number | null, ReadingChapter[]>()
  for (const chapter of chapters) {
    const volume = chapter.volume ?? null
    const list = groups.get(volume)
    if (list) list.push(chapter)
    else groups.set(volume, [chapter])
  }
  return [...groups.entries()]
    .sort(([left], [right]) => {
      if (left === null) return 1
      if (right === null) return -1
      return left - right
    })
    .map(([volume, list]) => ({
      volume,
      cover: volume === null ? null : (coverByVolume.get(volume) ?? null),
      chapters: [...list].sort((left, right) => left.startPage - right.startPage),
    }))
}

export function defaultVolumeCoverPage(
  chapters: readonly ReadingChapter[],
  volume: number,
): number | null {
  let first: ReadingChapter | null = null
  for (const chapter of chapters) {
    if (chapter.volume !== volume) continue
    if (!first || chapter.startPage < first.startPage) first = chapter
  }
  return first ? first.startPage : null
}

/** 清空显式卷封面后的自动封面：该卷首章起始页。 */
export function autoVolumeCover(
  chapters: readonly ReadingChapter[],
  pages: readonly ReadingPageRef[],
  volume: number,
): ReadingVolumeCover | null {
  const page = defaultVolumeCoverPage(chapters, volume)
  if (page === null) return null
  const found = pages.find((item) => item.index === page)
  if (!found) return null
  return { volume, page, fileId: found.fileId, explicit: false }
}

/** 设置/替换一组卷封面项（按卷号升序）。 */
export function withVolumeCover(
  covers: readonly ReadingVolumeCover[],
  cover: ReadingVolumeCover,
): ReadingVolumeCover[] {
  return [...covers.filter((item) => item.volume !== cover.volume), cover].sort(
    (left, right) => left.volume - right.volume,
  )
}

/** 后端按 200 字截断；前端草稿比较与保存使用同一归一口径。 */
export function normalizeComicNote(value: string | null | undefined): string | null {
  const text = (value ?? '').trim().slice(0, 200)
  return text.length > 0 ? text : null
}
