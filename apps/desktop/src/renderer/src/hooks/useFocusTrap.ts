import { onBeforeUnmount, watch, type Ref } from 'vue'

const FOCUSABLE =
  'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'

/**
 * 覆盖层焦点管理：打开时把焦点移进容器、Tab/Shift+Tab 在容器内循环，关闭时还原。
 * 只监听 Tab；Esc 等按键仍由各覆盖层自己处理。
 */
export function useFocusTrap(container: Ref<HTMLElement | null>, active: Ref<boolean>): void {
  let lastFocused: HTMLElement | null = null

  function focusables(): HTMLElement[] {
    const root = container.value
    if (!root) return []
    return Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(
      (node) => node.offsetParent !== null && !node.hasAttribute('aria-hidden'),
    )
  }

  function onKeydown(event: KeyboardEvent): void {
    if (!active.value || event.key !== 'Tab') return
    const items = focusables()
    if (!items.length) {
      event.preventDefault()
      container.value?.focus()
      return
    }
    const first = items[0]
    const last = items[items.length - 1]
    const current = document.activeElement as HTMLElement | null
    const inside = current != null && container.value?.contains(current)
    if (event.shiftKey) {
      if (!inside || current === first) {
        event.preventDefault()
        last.focus()
      }
    } else if (!inside || current === last) {
      event.preventDefault()
      first.focus()
    }
  }

  watch(active, (open) => {
    if (open) {
      lastFocused = document.activeElement as HTMLElement | null
      window.addEventListener('keydown', onKeydown, true)
      requestAnimationFrame(() => {
        focusables()[0]?.focus()
      })
      return
    }
    window.removeEventListener('keydown', onKeydown, true)
    lastFocused?.focus()
    lastFocused = null
  })

  onBeforeUnmount(() => {
    window.removeEventListener('keydown', onKeydown, true)
  })
}
