<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="resource-context-menu-layer"
      @pointerdown.self="close"
      @contextmenu.prevent="close"
    >
      <div
        ref="menuRef"
        class="resource-context-menu"
        role="menu"
        tabindex="-1"
        :style="{ left: `${left}px`, top: `${top}px` }"
        @keydown="onMenuKeydown"
      >
        <button
          v-for="item in items"
          :key="item.key"
          type="button"
          role="menuitem"
          tabindex="-1"
          class="resource-context-menu__item"
          :class="{ 'resource-context-menu__item--danger': item.danger }"
          :disabled="item.disabled"
          @click="choose(item)"
        >
          {{ item.label }}
        </button>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, toRef, watch } from 'vue'
import { useOverlayEscape } from '@/hooks/useOverlayEscape'
import type { ContextMenuItem } from '@/domain/resourceContextMenu'

const props = defineProps<{
  open: boolean
  x: number
  y: number
  items: ContextMenuItem[]
}>()
const emit = defineEmits<{
  select: [key: string]
  close: []
}>()

const VIEWPORT_MARGIN = 8
const menuRef = ref<HTMLElement | null>(null)
const left = ref(0)
const top = ref(0)

function close(): void {
  emit('close')
}

function enabledItems(): HTMLButtonElement[] {
  if (!menuRef.value) return []
  return Array.from(
    menuRef.value.querySelectorAll<HTMLButtonElement>('[role="menuitem"]:not(:disabled)'),
  )
}

async function placeAndFocus(): Promise<void> {
  left.value = props.x
  top.value = props.y
  await nextTick()
  const menu = menuRef.value
  if (!menu) return
  const width = menu.offsetWidth
  const height = menu.offsetHeight
  left.value = Math.max(
    VIEWPORT_MARGIN,
    Math.min(props.x, window.innerWidth - width - VIEWPORT_MARGIN),
  )
  top.value = Math.max(
    VIEWPORT_MARGIN,
    Math.min(props.y, window.innerHeight - height - VIEWPORT_MARGIN),
  )
  ;(enabledItems()[0] ?? menu).focus({ preventScroll: true })
}

function choose(item: ContextMenuItem): void {
  if (item.disabled) return
  emit('select', item.key)
}

function onMenuKeydown(event: KeyboardEvent): void {
  if (event.key === 'Tab') {
    event.preventDefault()
    close()
    return
  }
  if (
    event.key !== 'ArrowDown' &&
    event.key !== 'ArrowUp' &&
    event.key !== 'Home' &&
    event.key !== 'End'
  ) {
    return
  }
  event.preventDefault()
  const buttons = enabledItems()
  if (buttons.length === 0) return
  const current = buttons.indexOf(document.activeElement as HTMLButtonElement)
  let next = 0
  if (event.key === 'End') next = buttons.length - 1
  else if (event.key === 'ArrowDown') next = (current + 1 + buttons.length) % buttons.length
  else if (event.key === 'ArrowUp') next = (current <= 0 ? buttons.length : current) - 1
  buttons[next]?.focus()
}

function onViewportChange(): void {
  close()
}

function removeViewportListeners(): void {
  window.removeEventListener('resize', onViewportChange)
  window.removeEventListener('blur', onViewportChange)
  window.removeEventListener('scroll', onViewportChange, true)
}

watch(
  () => [props.open, props.x, props.y] as const,
  ([isOpen]) => {
    if (!isOpen) {
      removeViewportListeners()
      return
    }
    void placeAndFocus()
    window.addEventListener('resize', onViewportChange)
    window.addEventListener('blur', onViewportChange)
    window.addEventListener('scroll', onViewportChange, true)
  },
  { immediate: true },
)

useOverlayEscape(toRef(props, 'open'), close)
onBeforeUnmount(removeViewportListeners)
</script>

<style scoped lang="less">
.resource-context-menu-layer {
  position: fixed;
  inset: 0;
  z-index: var(--sm-z-popover);
}

.resource-context-menu {
  position: fixed;
  display: flex;
  flex-direction: column;
  min-width: 168px;
  padding: var(--sm-space-1);
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-raised);
  box-shadow: var(--sm-shadow-modal);
  outline: none;
}

.resource-context-menu__item {
  padding: var(--sm-space-2) var(--sm-space-3);
  border: 0;
  border-radius: var(--sm-radius-sm);
  background: transparent;
  color: var(--sm-color-text);
  font: inherit;
  font-size: var(--sm-font-base);
  line-height: var(--sm-line-tight);
  text-align: left;
  white-space: nowrap;
  cursor: pointer;

  &:hover:not(:disabled),
  &:focus-visible {
    background: var(--sm-color-primary-soft);
    color: var(--sm-color-primary);
    outline: none;
  }

  &:disabled {
    color: var(--sm-color-text-muted);
    opacity: 0.6;
    cursor: default;
  }

  &--danger:not(:disabled) {
    color: var(--sm-color-danger);
  }
}
</style>
