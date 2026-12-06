/**
 * 键盘事件目标是否落在可输入控件里：覆盖层的 Esc / 方向键不应打断输入。
 */
const TYPING_TARGET_SELECTOR =
  'input, textarea, [contenteditable="true"], .n-input, .n-base-selection, .n-select, .n-rate'

export function isTypingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false
  return Boolean(target.closest(TYPING_TARGET_SELECTOR))
}
