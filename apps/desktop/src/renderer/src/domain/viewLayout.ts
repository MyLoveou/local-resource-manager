/** 资源库浏览布局：视觉卡片（原网格/瀑布流）或紧凑单列列表。 */
export type BrowserLayout = 'visual' | 'compact'

export const DEFAULT_BROWSER_LAYOUT: BrowserLayout = 'visual'

/**
 * 归一持久化布局值：兼容早期尝试值 list/grid，其余未知值一律回到视觉布局。
 * 类型收窄后，store 与视图都无需再判非法值。
 */
export function normalizeBrowserLayout(value: unknown): BrowserLayout {
  if (value === 'compact' || value === 'list') return 'compact'
  return DEFAULT_BROWSER_LAYOUT
}
