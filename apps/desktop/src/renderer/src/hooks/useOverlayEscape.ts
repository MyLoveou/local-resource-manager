/**
 * 覆盖层的 Esc 关闭：挂载时监听 keydown，Esc 且不在输入目标里时调用 onClose，卸载移除。
 *
 * 各覆盖层的差异用选项保留：全屏时先退全屏、Esc 已由内部消费（如图片对比层）。
 */
import { onMounted, onUnmounted, type Ref } from 'vue'
import { isTypingTarget } from '@/utils/isTypingTarget'

export interface OverlayEscapeOptions {
  /** 输入目标里按 Esc 是否仍然关闭（默认 false：忽略，避免打断输入） */
  allowInTypingTarget?: boolean
  /** 处于全屏时 Esc 先退出全屏，不关闭覆盖层 */
  exitFullscreenFirst?: boolean
  /** 返回 true 表示这次 Esc 已被处理，不再调用 onClose */
  beforeClose?: () => boolean
}

export function useOverlayEscape(
  visible: Ref<boolean>,
  onClose: () => void,
  options: OverlayEscapeOptions = {},
): void {
  const { allowInTypingTarget = false, exitFullscreenFirst = false, beforeClose } = options

  function onKeydown(event: KeyboardEvent): void {
    if (!visible.value || event.key !== 'Escape') return
    event.preventDefault()
    if (beforeClose?.()) return
    if (exitFullscreenFirst && document.fullscreenElement) {
      void document.exitFullscreen()
      return
    }
    if (!allowInTypingTarget && isTypingTarget(event.target)) return
    onClose()
  }

  onMounted(() => window.addEventListener('keydown', onKeydown))
  onUnmounted(() => window.removeEventListener('keydown', onKeydown))
}
