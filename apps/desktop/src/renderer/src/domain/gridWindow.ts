/**
 * 图片网格窗口化（DOM 虚拟滚动）的纯计算逻辑。
 *
 * boxes 来自 justified-layout：按行优先排列，行内 top 相同、行的 top 递增，
 * 因此 `top` 与 `top + height` 在数组里单调不减。可以二分定位可见区间，
 * 避免每次滚动都线性扫描全部 tile。
 */

/** justified-layout 输出的 box 中布局需要的字段 */
export interface GridBox {
  left: number
  top: number
  width: number
  height: number
}

/** 需要渲染的 box 区间 [start, end)，以及把区间对齐到滚动位置所需的信息 */
export interface GridWindow {
  /** 第一个需要渲染的 box 下标（含） */
  start: number
  /** 最后一个需要渲染的 box 下标（不含） */
  end: number
  /** 首个需要渲染 box 的 top，渲染时用 translateY(offset) 把该行推到视口位置 */
  offset: number
  /** 滚动容器总高度（取布局 containerHeight，保证滚动条稳定） */
  totalHeight: number
}

export interface GridWindowInput {
  boxes: readonly GridBox[]
  scrollTop: number
  /** 滚动容器可视高度（clientHeight） */
  viewportHeight: number
  /** 上下额外渲染的像素，默认 GRID_OVERSCAN_PX */
  overscan?: number
  /** 布局总高度；缺省时用最后一个 box 的 bottom 兜底 */
  containerHeight?: number
}

/** 默认 overscan：视口上下各多渲染 600px，滚动时不会出现边缘白屏 */
export const GRID_OVERSCAN_PX = 600

/** 计算滚动视口内需要渲染的 box 区间 */
export function computeGridWindow(input: GridWindowInput): GridWindow {
  const { boxes } = input
  const totalHeight = resolveTotalHeight(boxes, input.containerHeight)
  const scrollTop = Math.max(0, finiteOrZero(input.scrollTop))
  const viewportHeight = Math.max(0, finiteOrZero(input.viewportHeight))
  const overscan = Math.max(0, finiteOrZero(input.overscan ?? GRID_OVERSCAN_PX))
  if (boxes.length === 0) return { start: 0, end: 0, offset: 0, totalHeight }

  const windowTop = scrollTop - overscan
  const windowBottom = scrollTop + viewportHeight + overscan
  // 第一个 bottom 越过窗口上沿的 box（该 box 与窗口相交，可能只露出一部分）
  const start = firstIndexWhere(boxes, (box) => box.top + box.height > windowTop)
  // 第一个 top 落在窗口下沿及之后的 box（其后的 box 都不再与窗口相交）
  const end = firstIndexWhere(boxes, (box) => box.top >= windowBottom)
  if (start >= end) {
    const offset = start < boxes.length ? boxes[start].top : totalHeight
    return { start, end: start, offset, totalHeight }
  }
  return { start, end, offset: boxes[start].top, totalHeight }
}

/** 在单调不减的 boxes 中找第一个满足 predicate 的下标，找不到返回 length */
function firstIndexWhere(boxes: readonly GridBox[], predicate: (box: GridBox) => boolean): number {
  let low = 0
  let high = boxes.length
  while (low < high) {
    const mid = (low + high) >> 1
    if (predicate(boxes[mid])) high = mid
    else low = mid + 1
  }
  return low
}

function resolveTotalHeight(
  boxes: readonly GridBox[],
  containerHeight: number | undefined,
): number {
  if (typeof containerHeight === 'number') return Math.max(0, finiteOrZero(containerHeight))
  const last = boxes[boxes.length - 1]
  return last ? last.top + last.height : 0
}

function finiteOrZero(value: number): number {
  return Number.isFinite(value) ? value : 0
}
