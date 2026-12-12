/**
 * 覆盖层的 Esc 关闭：可见时注册进覆盖层栈，隐藏时注销。
 *
 * 栈按打开顺序管理，一次 Esc 只关最上面那一层（见 application/stores/overlayLayers）。
 * 各覆盖层的差异用选项保留：全屏时先退全屏、Esc 已由内部消费（如图片对比层）。
 */
import { onScopeDispose, watch, type Ref } from 'vue'
import {
  registerLayer,
  setTypingTargetMatcher,
  type OverlayLayer,
} from '@/application/stores/overlayLayers'
import { isTypingTarget } from '@/utils/isTypingTarget'

// 渲染层的输入控件判定更细（naive-ui 的 .n-input/.n-base-selection 等），注入给 Esc 分发器。
setTypingTargetMatcher(isTypingTarget)

export interface OverlayEscapeOptions {
  /** 输入目标里按 Esc 是否仍然关闭（默认 false：忽略，避免打断输入） */
  allowInTypingTarget?: boolean
  /** 处于全屏时 Esc 先退出全屏，不关闭覆盖层 */
  exitFullscreenFirst?: boolean
  /** 返回 true 表示这次 Esc 已被处理，不再调用 onClose */
  beforeClose?: () => boolean
}

let nextLayerId = 0

export function useOverlayEscape(
  visible: Ref<boolean>,
  onClose: () => void,
  options: OverlayEscapeOptions = {},
): void {
  const layer: OverlayLayer = {
    id: `overlay-${++nextLayerId}`,
    close: onClose,
    allowInTypingTarget: options.allowInTypingTarget,
    exitFullscreenFirst: options.exitFullscreenFirst,
    beforeClose: options.beforeClose,
  }
  let unregister: (() => void) | null = null

  watch(
    visible,
    (value) => {
      if (value) {
        if (!unregister) unregister = registerLayer(layer)
        return
      }
      unregister?.()
      unregister = null
    },
    { immediate: true },
  )

  onScopeDispose(() => {
    unregister?.()
    unregister = null
  })
}
