/**
 * 元数据（信息）面板宽度：左缘拖动 / 方向键调整 / 双击重置，并记住上次宽度。
 * 约束与计算在 domain/infoPanelWidth.ts（纯函数，有单测）。
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  INFO_PANEL_DEFAULT_WIDTH,
  INFO_PANEL_KEYBOARD_STEP,
  INFO_PANEL_MIN_WIDTH,
  clampInfoPanelWidth,
  infoPanelMaxWidth,
} from '@/domain'

const STORAGE_KEY = 'sm.infoPanelWidth'

export function useInfoPanelWidth() {
  const viewportWidth = ref(typeof window === 'undefined' ? 1440 : window.innerWidth)
  function readStoredWidth(): number {
    try {
      const raw = localStorage.getItem(STORAGE_KEY)
      if (raw != null && raw !== '') {
        const value = Number(raw)
        if (Number.isFinite(value)) return value
      }
    } catch {
      // 存储不可用时回退默认宽度
    }
    return INFO_PANEL_DEFAULT_WIDTH
  }
  const panelWidth = ref(clampInfoPanelWidth(readStoredWidth(), viewportWidth.value))
  const maxWidth = computed(() => infoPanelMaxWidth(viewportWidth.value))
  let drag: { pointerId: number; startX: number; startWidth: number } | null = null

  function persist(): void {
    try {
      localStorage.setItem(STORAGE_KEY, String(panelWidth.value))
    } catch {
      // 仅尺寸记忆失败，不影响当前会话拖动
    }
  }
  function setPanelWidth(width: number): void {
    panelWidth.value = clampInfoPanelWidth(width, viewportWidth.value)
  }
  function startResize(event: PointerEvent): void {
    if (event.button !== 0) return
    event.preventDefault()
    drag = { pointerId: event.pointerId, startX: event.clientX, startWidth: panelWidth.value }
    ;(event.currentTarget as HTMLElement).setPointerCapture?.(event.pointerId)
  }
  function moveResize(event: PointerEvent): void {
    if (!drag || drag.pointerId !== event.pointerId) return
    // 面板在右侧：向左拖（clientX 变小）→ 宽度增加。
    setPanelWidth(drag.startWidth + drag.startX - event.clientX)
  }
  function endResize(event: PointerEvent): void {
    if (!drag || drag.pointerId !== event.pointerId) return
    drag = null
    try {
      ;(event.currentTarget as HTMLElement).releasePointerCapture?.(event.pointerId)
    } catch {
      // 已释放时忽略
    }
    persist()
  }
  function onResizeKeydown(event: KeyboardEvent): void {
    if (event.key === 'ArrowLeft') setPanelWidth(panelWidth.value + INFO_PANEL_KEYBOARD_STEP)
    else if (event.key === 'ArrowRight') setPanelWidth(panelWidth.value - INFO_PANEL_KEYBOARD_STEP)
    else if (event.key === 'Home') setPanelWidth(INFO_PANEL_MIN_WIDTH)
    else if (event.key === 'End') setPanelWidth(infoPanelMaxWidth(viewportWidth.value))
    else return
    event.preventDefault()
    persist()
  }
  function onViewportResize(): void {
    viewportWidth.value = window.innerWidth
    setPanelWidth(panelWidth.value)
  }

  onMounted(() => window.addEventListener('resize', onViewportResize))
  onBeforeUnmount(() => {
    window.removeEventListener('resize', onViewportResize)
    drag = null
  })
  return {
    panelWidth,
    maxWidth,
    start: startResize,
    move: moveResize,
    end: endResize,
    onKey: onResizeKeydown,
  }
}
