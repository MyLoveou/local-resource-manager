/**
 * 漫画阅读器的纯状态换算：阅读偏好、翻页边界、双页拼版与滚动定位。
 *
 * 阅读器 hook 只负责把 DOM 与请求接进来，这些与浏览器无关的规则放在这里，
 * 便于单测覆盖（单页/双页/连续滚动、RTL 方向、首尾边界）。
 */
export type ComicReaderMode = 'single' | 'double' | 'scroll'
export type ComicReaderFit = 'contain' | 'width' | 'height'
export type ComicReaderDirection = 'rtl' | 'ltr'

export function parseComicReaderMode(value: string | null): ComicReaderMode {
  return value === 'double' || value === 'scroll' ? value : 'single'
}

export function parseComicReaderFit(value: string | null): ComicReaderFit {
  return value === 'width' || value === 'height' ? value : 'contain'
}

export function parseComicReaderDirection(value: string | null): ComicReaderDirection {
  return value === 'ltr' ? 'ltr' : 'rtl'
}

export function clampComicPage(index: number, total: number): number {
  return Math.min(Math.max(index, 0), Math.max(total - 1, 0))
}

/** 双页模式一次翻两页，其余模式一次一页。 */
export function comicStepSize(mode: ComicReaderMode): number {
  return mode === 'double' ? 2 : 1
}

/** 屏幕左右按钮对应前进还是后退：日漫从右往左翻页。 */
export function comicSideOffset(side: -1 | 1, direction: ComicReaderDirection): number {
  return direction === 'rtl' ? -side : side
}

export function comicStepTarget(
  current: number,
  delta: number,
  mode: ComicReaderMode,
  total: number,
): number {
  return clampComicPage(current + delta * comicStepSize(mode), total)
}

export function canComicStep(
  current: number,
  side: -1 | 1,
  mode: ComicReaderMode,
  direction: ComicReaderDirection,
  total: number,
): boolean {
  const next = current + comicSideOffset(side, direction) * comicStepSize(mode)
  return next >= 0 && next <= Math.max(total - 1, 0)
}

/** 当前页要铺开的页面：双页是相邻两页，RTL 时倒序。 */
export function comicSpread<T>(
  pages: readonly T[],
  current: number,
  mode: ComicReaderMode,
  direction: ComicReaderDirection,
): T[] {
  if (mode !== 'double') {
    const page = pages[current]
    return page === undefined ? [] : [page]
  }
  const list = [pages[current], pages[current + 1]].filter((page): page is T => page !== undefined)
  return direction === 'rtl' ? list.reverse() : list
}

/** 以视口内参考线为准，取最后一个已越过的页；没有页元素时停在第 0 页。 */
export function comicPageAtLine(
  tops: readonly (number | null | undefined)[],
  line: number,
): number {
  let found = 0
  tops.forEach((top, index) => {
    if (top != null && top <= line) found = index
  })
  return found
}
