<template>
  <nav ref="navRef" class="menu-bar" :class="{ collapsed: isCollapsed }" :style="navStyle">
    <n-menu
      class="menu-bar__menu"
      :options="menuOptions"
      :value="activeKey"
      :collapsed="isCollapsed"
      :collapsed-width="64"
      :collapsed-icon-size="22"
      @update:value="onSelect"
    />
    <button
      class="menu-bar__toggle"
      type="button"
      :title="
        isCollapsed
          ? t('expandSidebar' /* i18n: 展开侧栏 */)
          : t('collapseSidebar' /* i18n: 收起侧栏 */)
      "
      @click="toggleCollapsed"
    >
      {{ isCollapsed ? '»' : '«' }}
    </button>
    <span
      v-if="!isCollapsed"
      class="menu-bar__resize"
      :title="t('resizeSidebar' /* i18n: 拖动调整侧栏宽度 */)"
      @pointerdown.prevent="startResize"
    />
  </nav>
</template>

<script setup lang="ts">
import { computed, h, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { NMenu, type MenuOption } from 'naive-ui'
import { Icon } from '@iconify/vue'
import type { MenuItem } from '@/domain/menu'

const props = withDefaults(
  defineProps<{
    items: MenuItem[]
    collapsed?: boolean
  }>(),
  { collapsed: undefined },
)

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const navRef = ref<HTMLElement | null>(null)
const width = ref(clampWidth(Number(localStorage.getItem('menu-width')) || 200))
const internalCollapsed = ref(localStorage.getItem('menu-collapsed') === '1')
const isCollapsed = computed(() => props.collapsed ?? internalCollapsed.value)

const navStyle = computed(() => {
  if (isCollapsed.value) return undefined
  return { flexBasis: `${width.value}px`, width: `${width.value}px`, maxWidth: `${width.value}px` }
})

const activeKey = computed(() => {
  if (route.path.startsWith('/library/')) {
    const type = route.params.type
    return typeof type === 'string' && type ? `/library/${type}` : '/library/image'
  }
  if (route.path.startsWith('/collections/')) return '/collections'
  if (route.path.startsWith('/characters/')) return '/characters'
  if (route.path.startsWith('/persons/')) return '/persons'
  if (route.path.startsWith('/timelines/')) return '/timelines'
  if (route.path.startsWith('/maps/')) return '/maps'
  if (route.path.startsWith('/tags/')) return '/tags'
  if (route.path.startsWith('/audio/albums')) return '/audio/albums'
  if (route.path.startsWith('/audio/artists')) return '/audio/artists'
  return route.path
})

const menuOptions = computed<MenuOption[]>(() => props.items.map(toMenuOption))

function toMenuOption(item: MenuItem): MenuOption {
  if (item.type === 'group') {
    return {
      type: 'group',
      key: item.key,
      label: item.label,
      children: item.children?.map(toMenuOption),
    }
  }
  return {
    key: item.key,
    label: item.label,
    disabled: item.disabled,
    icon: item.icon ? () => h(Icon, { icon: `mdi:${item.icon}` }) : undefined,
    children: item.children?.map(toMenuOption),
  }
}

function clampWidth(value: number): number {
  if (!Number.isFinite(value)) return 200
  return Math.min(360, Math.max(160, Math.round(value)))
}

function onSelect(key: string): void {
  if (key.startsWith('/')) router.push(key)
}

function toggleCollapsed(): void {
  if (props.collapsed === undefined) {
    internalCollapsed.value = !internalCollapsed.value
    localStorage.setItem('menu-collapsed', internalCollapsed.value ? '1' : '0')
  }
}

function startResize(event: PointerEvent): void {
  const startX = event.clientX
  const startWidth = width.value
  const target = event.currentTarget as HTMLElement
  target.setPointerCapture(event.pointerId)
  const move = (moveEvent: PointerEvent): void => {
    width.value = clampWidth(startWidth + moveEvent.clientX - startX)
  }
  const up = (): void => {
    window.removeEventListener('pointermove', move)
    window.removeEventListener('pointerup', up)
    localStorage.setItem('menu-width', String(width.value))
  }
  window.addEventListener('pointermove', move)
  window.addEventListener('pointerup', up)
}

watch(
  () => props.collapsed,
  (value) => {
    if (value !== undefined) internalCollapsed.value = value
  },
)

onBeforeUnmount(() => {
  localStorage.setItem('menu-width', String(width.value))
})
</script>

<style scoped lang="less">
.menu-bar {
  position: relative;
  display: flex;
  flex-direction: column;
  flex: 0 0 200px;
  width: 200px;
  max-width: 200px;
  min-width: 0;
  height: 100%;
  padding: 10px 0 44px;
  background: var(--sm-color-bg-surface);
  border-right: 1px solid var(--sm-color-border);
  box-sizing: border-box;
  overflow: hidden;
  transition: width 0.2s ease;

  &.collapsed {
    flex-basis: 64px;
    width: 64px;
    max-width: 64px;
  }
}

.menu-bar__menu {
  flex: 1 1 auto;
  min-height: 0;
  overflow-x: hidden;
  overflow-y: auto;
  padding: 0 8px;

  :deep(.n-menu-item-content) {
    border-radius: var(--sm-radius-control);
  }

  :deep(.n-menu-item-content--selected) {
    box-shadow: inset 2px 0 0 var(--sm-color-primary);
  }

  :deep(.n-menu-item-group-title) {
    padding-top: 14px;
    padding-bottom: 4px;
    color: var(--sm-color-text-muted);
    font-size: var(--sm-font-xs);
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  &::-webkit-scrollbar {
    width: 6px;
  }

  &::-webkit-scrollbar-thumb {
    background: var(--sm-color-border);
    border-radius: 3px;
  }
}

.menu-bar__toggle {
  position: absolute;
  right: 8px;
  bottom: 8px;
  width: 26px;
  height: 26px;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-sm);
  background: var(--sm-color-bg-surface);
  color: var(--sm-color-text-muted);
  cursor: pointer;
  line-height: 1;
}

.menu-bar__toggle:hover {
  border-color: var(--sm-color-border-strong);
  background: var(--sm-color-bg-muted);
  color: var(--sm-color-text);
}

.menu-bar__resize {
  position: absolute;
  top: 0;
  right: -3px;
  width: 6px;
  height: 100%;
  cursor: col-resize;
  z-index: 2;
}
</style>
