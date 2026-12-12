/**
 * 覆盖层栈：记录媒体覆盖层（图片/视频/音频/模型预览）的打开顺序，
 * 让一次 Esc 只关最上面那一层。
 *
 * 设计要点：
 * - 覆盖层不再各自 `window.addEventListener('keydown')`，而是注册进这个栈；
 * - 只装一个 window 冒泡阶段的监听器，且晚于 naive-ui 的 document 监听器，
 *   所以「弹窗在覆盖层之上」时由 naive-ui（其 FocusTrap 自带栈）处理 Esc，我们直接跳过；
 * - 打开顺序即栈序，关闭只取栈顶，避免一次 Esc 连关两层。
 */

export interface OverlayLayer {
  /** 稳定标识，用于注销 */
  id: string
  /** 关闭这一层（由调用方把 visible 置 false 或执行等价关闭动作） */
  close: () => void
  /** 输入目标里按 Esc 是否仍然关闭（默认 false：忽略，避免打断输入） */
  allowInTypingTarget?: boolean
  /** 处于全屏时 Esc 先退出全屏，不关闭覆盖层 */
  exitFullscreenFirst?: boolean
  /** 返回 true 表示这次 Esc 已被自己消费（例如图片对比层先关对比），不再关闭覆盖层 */
  beforeClose?: () => boolean
}

export interface EscapeContext {
  top: OverlayLayer | null
  /** 有可见的 naive-ui 弹窗（弹窗在最上层，Esc 归它） */
  modalOpen: boolean
  /** 事件目标在输入控件里 */
  inTypingTarget: boolean
  /** 事件目标在 naive-ui 的浮层里（下拉菜单/气泡卡片自己处理 Esc） */
  inNaivePopup: boolean
  /** 当前有全屏元素 */
  fullscreen: boolean
}

export type EscapeAction = 'ignore' | 'handled' | 'exit-fullscreen' | 'close'

const layers: OverlayLayer[] = []

/** 当前栈深（调试与测试用）。 */
export function layerDepth(): number {
  return layers.length
}

/** 栈顶覆盖层；空栈返回 null。 */
export function topLayer(): OverlayLayer | null {
  return layers.length ? layers[layers.length - 1] : null
}

/** 注册一层，返回注销函数（幂等）。 */
export function registerLayer(layer: OverlayLayer): () => void {
  unregisterLayer(layer.id)
  layers.push(layer)
  installEscapeDispatcher()
  let active = true
  return () => {
    if (!active) return
    active = false
    unregisterLayer(layer.id)
  }
}

export function unregisterLayer(id: string): void {
  const index = layers.findIndex((layer) => layer.id === id)
  if (index >= 0) layers.splice(index, 1)
}

/** 关闭栈顶一层；空栈返回 false。先出栈再关闭，保证一次 Esc 只降一层。 */
export function closeTopLayer(): boolean {
  const top = layers.pop()
  if (!top) return false
  top.close()
  return true
}

/** 纯决策：给定上下文，判断这一下 Esc 该做什么（便于单测，不碰 DOM）。 */
export function decideEscape(context: EscapeContext): EscapeAction {
  const { top, modalOpen, inTypingTarget, inNaivePopup, fullscreen } = context
  if (!top) return 'ignore'
  // 弹窗在覆盖层之上：让 naive-ui 的 FocusTrap 栈决定关哪个弹窗。
  if (modalOpen) return 'ignore'
  // 下拉菜单/选择器/气泡卡片自己响应 Esc，别顺手关掉整层。
  if (inNaivePopup) return 'ignore'
  if (inTypingTarget && !top.allowInTypingTarget) return 'ignore'
  if (top.beforeClose?.()) return 'handled'
  if (top.exitFullscreenFirst && fullscreen) return 'exit-fullscreen'
  return 'close'
}

const POPUP_SELECTOR = [
  '.n-popover',
  '.n-base-select-menu',
  '.n-dropdown-menu',
  '.n-date-panel',
  '.v-binder-follower-container',
].join(',')

/** 输入目标判定：默认只认原生可输入控件；渲染层可注入更细的判定（如 naive-ui 控件）。 */
type TypingMatcher = (target: EventTarget | null) => boolean

function defaultTypingMatcher(target: EventTarget | null): boolean {
  if (typeof HTMLElement === 'undefined' || !(target instanceof HTMLElement)) return false
  if (target.isContentEditable) return true
  return /^(input|textarea|select)$/i.test(target.tagName)
}

let typingMatcher: TypingMatcher = defaultTypingMatcher

export function setTypingTargetMatcher(matcher: TypingMatcher): void {
  typingMatcher = matcher
}

function hasVisibleModal(): boolean {
  if (typeof document === 'undefined') return false
  const wrappers = document.querySelectorAll('.n-modal-body-wrapper, .n-drawer')
  for (const wrapper of wrappers) {
    if (wrapper instanceof HTMLElement && wrapper.getClientRects().length > 0) return true
  }
  return false
}

function isInNaivePopup(target: EventTarget | null): boolean {
  if (typeof Element === 'undefined' || !(target instanceof Element)) return false
  return target.closest(POPUP_SELECTOR) !== null
}

let dispatcherInstalled = false

function onKeydown(event: KeyboardEvent): void {
  if (event.key !== 'Escape') return
  const action = decideEscape({
    top: topLayer(),
    modalOpen: hasVisibleModal(),
    inTypingTarget: typingMatcher(event.target),
    inNaivePopup: isInNaivePopup(event.target),
    fullscreen: typeof document !== 'undefined' && document.fullscreenElement !== null,
  })
  if (action === 'ignore') return
  event.preventDefault()
  if (action === 'handled') return
  if (action === 'exit-fullscreen') {
    void document.exitFullscreen()
    return
  }
  closeTopLayer()
}

/** 装一次全局 Esc 监听（幂等）。注册第一层时自动调用。 */
export function installEscapeDispatcher(): void {
  if (dispatcherInstalled || typeof window === 'undefined') return
  dispatcherInstalled = true
  // 冒泡阶段 + window：晚于 naive-ui 挂在 document 上的监听器执行。
  window.addEventListener('keydown', onKeydown)
}

/** 仅测试用：清空栈与监听标记。 */
export function resetLayersForTests(): void {
  layers.length = 0
  if (typeof window !== 'undefined') window.removeEventListener('keydown', onKeydown)
  dispatcherInstalled = false
}
