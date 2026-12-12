/**
 * 键盘与鼠标共用的修饰键语义：Shift = 范围选择，Ctrl/Cmd = 追加/取消，无修饰 = 打开。
 *
 * 鼠标侧的历史行为在 application/stores/selection 与 useResourceBrowserActions 里已经成型
 * （单击选中、Ctrl 切换、Shift 范围）；键盘激活（Enter/Space）复用同一份判定，
 * 避免出现「鼠标能多选、键盘只能打开」的第二套规则。
 */
export interface ModifierState {
  shiftKey?: boolean
  ctrlKey?: boolean
  metaKey?: boolean
}

export type SelectionIntent = 'open' | 'toggle' | 'range'

/** Shift 优先于 Ctrl/Cmd（与鼠标侧先判 shiftKey 的顺序一致）。 */
export function resolveSelectionIntent(modifiers: ModifierState | undefined): SelectionIntent {
  if (!modifiers) return 'open'
  if (modifiers.shiftKey) return 'range'
  if (modifiers.ctrlKey || modifiers.metaKey) return 'toggle'
  return 'open'
}
