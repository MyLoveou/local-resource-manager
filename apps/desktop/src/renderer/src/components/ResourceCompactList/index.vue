<template>
  <div ref="scrollRef" class="compact-resource-list" @keydown="handleKeydown">
    <div class="compact-resource-list__spacer" :style="{ height: `${totalSize}px` }">
      <div
        v-for="vItem in virtualItems"
        :key="vItem.index"
        class="compact-resource-list__cell"
        :data-card-index="vItem.index"
        :style="cellStyle(vItem)"
      >
        <button
          v-if="items[vItem.index]"
          type="button"
          class="compact-resource-row"
          :class="{
            'compact-resource-row--selected':
              items[vItem.index].selectable !== false && isSelected(items[vItem.index].id),
          }"
          :aria-pressed="
            items[vItem.index].selectable === false ? undefined : isSelected(items[vItem.index].id)
          "
          :tabindex="vItem.index === focusIndex ? 0 : -1"
          :title="items[vItem.index].title"
          @focus="focusIndex = vItem.index"
          @click="emit('cardClick', $event, items[vItem.index].id)"
          @keydown.enter.prevent="emit('cardOpen', items[vItem.index].id, $event)"
          @keydown.space.prevent="emit('cardOpen', items[vItem.index].id, $event)"
          @contextmenu="emit('cardMenu', $event, items[vItem.index].id)"
        >
          <span class="compact-resource-row__cover">
            <img
              v-if="items[vItem.index].coverUrl"
              :src="items[vItem.index].coverUrl"
              :alt="items[vItem.index].title || t('cover' /* i18n: 封面 */)"
              class="compact-resource-row__img"
              loading="lazy"
              decoding="async"
            />
            <span v-else>{{ t('noCover' /* i18n: 无封面 */) }}</span>
          </span>
          <span class="compact-resource-row__title">{{ items[vItem.index].title }}</span>
          <span v-if="items[vItem.index].badge" class="compact-resource-row__badge">
            {{ items[vItem.index].badge }}
          </span>
        </button>
      </div>
    </div>
    <div v-if="$slots.footer" class="compact-resource-list__footer">
      <slot name="footer" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { computed, nextTick, ref, watch } from 'vue'
import { useVirtualizer, type VirtualItem } from '@tanstack/vue-virtual'

const { t } = useI18n()

export interface CompactResourceItem {
  id: number
  title: string
  coverUrl: string
  badge?: string
  /** 合集卡等不可选中项传 false */
  selectable?: boolean
}

const ROW_HEIGHT = 52
const ROW_GAP = 4
const PADDING = 8
/** 视口末尾剩余行数小于此值时请求下一页。 */
const NEAR_END_ROWS = 12

const props = withDefaults(
  defineProps<{
    items?: CompactResourceItem[]
    selectedIds?: number[]
    hasMore?: boolean
    loadingMore?: boolean
  }>(),
  {
    items: () => [],
    selectedIds: () => [],
    hasMore: true,
    loadingMore: false,
  },
)

const emit = defineEmits<{
  nearEnd: []
  cardClick: [MouseEvent, number]
  cardOpen: [number, KeyboardEvent]
  cardMenu: [MouseEvent, number]
}>()

const items = computed(() => props.items ?? [])
const scrollRef = ref<HTMLElement | null>(null)
const focusIndex = ref(0)

function isSelected(itemId: number): boolean {
  return props.selectedIds.includes(itemId)
}

function focusRow(index: number): void {
  const length = items.value.length
  if (length === 0) return
  const next = Math.min(Math.max(index, 0), length - 1)
  focusIndex.value = next
  virtualizer.value.scrollToIndex(next, { align: 'auto' })
  void nextTick(() => {
    const row = scrollRef.value?.querySelector<HTMLElement>(
      `[data-card-index="${next}"] .compact-resource-row`,
    )
    row?.focus()
  })
}

function handleKeydown(event: KeyboardEvent): void {
  if (event.altKey || event.ctrlKey || event.metaKey) return
  const cell = (event.target as HTMLElement | null)?.closest?.('[data-card-index]')
  if (!(cell instanceof HTMLElement)) return
  const index = Number(cell.dataset.cardIndex)
  if (!Number.isFinite(index)) return
  let next: number | null = null
  if (event.key === 'ArrowUp') next = index - 1
  else if (event.key === 'ArrowDown') next = index + 1
  else if (event.key === 'Home') next = 0
  else if (event.key === 'End') next = items.value.length - 1
  if (next === null) return
  event.preventDefault()
  focusRow(next)
}

watch(
  () => items.value.length,
  (length) => {
    if (length === 0) {
      focusIndex.value = 0
      return
    }
    if (focusIndex.value >= length) focusIndex.value = length - 1
  },
)

const virtualizer = useVirtualizer(
  computed(() => ({
    count: items.value.length,
    getScrollElement: () => scrollRef.value,
    estimateSize: () => ROW_HEIGHT,
    overscan: 6,
    gap: ROW_GAP,
    paddingStart: PADDING,
    paddingEnd: PADDING,
  })),
)
const virtualItems = computed(() => virtualizer.value.getVirtualItems())
const totalSize = computed(() => virtualizer.value.getTotalSize())

function cellStyle(vItem: VirtualItem): Record<string, string> {
  return {
    position: 'absolute',
    top: '0',
    left: '0',
    width: '100%',
    height: `${vItem.size}px`,
    transform: `translateY(${vItem.start}px)`,
  }
}

let lastEmittedLength = -1

function maybeEmitNearEnd(): void {
  const length = items.value.length
  if (length === 0 || !props.hasMore || props.loadingMore) return
  const visible = virtualizer.value.getVirtualItems()
  const maxIndex = visible.length > 0 ? Math.max(...visible.map((item) => item.index)) : -1
  const near = maxIndex >= length - NEAR_END_ROWS
  const el = scrollRef.value
  const unfilled = Boolean(el && el.scrollHeight <= el.clientHeight + 1)
  if ((near || unfilled) && lastEmittedLength !== length) {
    lastEmittedLength = length
    emit('nearEnd')
  }
}

watch(
  () => items.value.length,
  () => {
    lastEmittedLength = -1
  },
)
watch([virtualItems, items, () => props.loadingMore, () => props.hasMore], maybeEmitNearEnd, {
  flush: 'post',
})
</script>

<style scoped lang="less">
.compact-resource-list {
  height: 100%;
  overflow: auto;
  position: relative;
  box-sizing: border-box;
}

.compact-resource-list__spacer {
  position: relative;
  width: 100%;
}

.compact-resource-list__cell {
  overflow: hidden;
}

.compact-resource-row {
  display: flex;
  align-items: center;
  gap: var(--sm-space-3);
  width: 100%;
  height: 100%;
  padding: 0 var(--sm-space-3);
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-raised);
  color: var(--sm-color-text);
  font: inherit;
  text-align: left;
  cursor: pointer;
  box-sizing: border-box;

  &:hover {
    border-color: var(--sm-color-border-strong);
    background: var(--sm-color-bg-surface);
  }

  &:focus-visible {
    outline: 2px solid var(--sm-color-primary);
    outline-offset: 1px;
  }

  &--selected {
    border-color: var(--sm-color-primary);
    background: var(--sm-color-primary-soft);
    box-shadow: inset 2px 0 0 var(--sm-color-primary);
  }
}

.compact-resource-row__cover {
  display: flex;
  flex: 0 0 36px;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  overflow: hidden;
  border-radius: var(--sm-radius-sm);
  background: var(--sm-color-bg-muted);
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  text-align: center;
}

.compact-resource-row__img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.compact-resource-row__title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: var(--sm-font-base);
}

.compact-resource-row--selected .compact-resource-row__title {
  color: var(--sm-color-primary);
  font-weight: 600;
}

.compact-resource-row__badge {
  flex: none;
  padding: 2px 6px;
  border-radius: var(--sm-radius-sm);
  background: var(--sm-color-bg-muted);
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}

.compact-resource-list__footer {
  padding: 12px 8px 20px;
  text-align: center;
  font-size: var(--sm-font-base);
  color: var(--sm-color-text-muted);
}
</style>
