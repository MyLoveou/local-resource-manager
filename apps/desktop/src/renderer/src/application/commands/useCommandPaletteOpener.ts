/**
 * 命令面板打开器：全局 Ctrl/Cmd+K、叠层守卫、焦点记录与还原。
 *
 * - 无论焦点在哪（含 input/textarea）都接管 Ctrl/Cmd+K；
 * - 已有覆盖层置顶（overlayLayers）或可见的 naive-ui 弹窗/抽屉时不打开；
 * - 面板打开状态只活在 ToolBar 生命周期内，不落 store。
 * 面板的开/关渲染与 Esc 栈注册由 components/CommandPalette 负责。
 */
import { nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { topLayer } from '@/application/stores/overlayLayers'

const NAIVE_MODAL_SELECTOR = '.n-modal-body-wrapper, .n-drawer'

/** naive-ui 弹窗/抽屉不在 overlayLayers 栈里，用可见性做等价守卫，避免叠层抢 Esc。 */
function hasVisibleNaiveModal(): boolean {
  if (typeof document === 'undefined') return false
  return [...document.querySelectorAll(NAIVE_MODAL_SELECTOR)].some(
    (element) => element instanceof HTMLElement && element.getClientRects().length > 0,
  )
}

export function useCommandPaletteOpener() {
  const open = ref(false)
  let trigger: HTMLElement | null = null

  function openPalette(): void {
    if (open.value) return
    const active = document.activeElement
    trigger = active instanceof HTMLElement ? active : null
    open.value = true
  }

  function onGlobalKey(event: KeyboardEvent): void {
    if (!(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== 'k') return
    event.preventDefault()
    if (open.value) return
    if (topLayer() !== null || hasVisibleNaiveModal()) return
    openPalette()
  }

  watch(open, (value) => {
    if (value) return
    const target = trigger
    trigger = null
    void nextTick(() => {
      if (target?.isConnected) target.focus()
    })
  })

  onMounted(() => window.addEventListener('keydown', onGlobalKey))
  onUnmounted(() => window.removeEventListener('keydown', onGlobalKey))

  return { open, openPalette }
}
