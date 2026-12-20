<template>
  <div ref="scrollRef" class="justified-media-grid" @scroll="onScroll">
    <div
      v-if="tiles.length > 0"
      class="justified-media-grid__sizer"
      :style="{ height: `${gridWindow.totalHeight}px` }"
    >
      <PhotoRow
        v-if="visibleTiles.length > 0"
        :photos="visibleTiles"
        :layout="visibleLayout"
        :selected-ids="selectedIds"
        :interactive="interactive"
        :style="{ transform: `translateY(${gridWindow.offset}px)` }"
        @select="$emit('select', $event)"
        @open="$emit('open', $event)"
        @card-click="(event, id) => $emit('cardClick', event, id)"
        @select-intent="(intent, id) => $emit('selectIntent', intent, id)"
        @menu-request="(event, id) => $emit('cardMenu', event, id)"
      />
    </div>
    <div v-if="tiles.length > 0" class="justified-media-grid__footer">
      <span v-if="loadingMore">{{ t('loading' /* i18n: 加载中… */) }}</span>
      <button
        v-else-if="hasMore"
        type="button"
        class="justified-media-grid__more"
        @click="$emit('loadMore')"
      >
        {{ t('loadMore' /* i18n: 加载更多 */) }}
      </button>
      <span v-else
        >{{ t('allLoaded' /* i18n: 已加载全部 */) }}
        {{ t('itemCount' /* i18n: {count} 项 */, { count: total }) }}</span
      >
    </div>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { computed, nextTick, onMounted, ref, shallowRef, watch } from 'vue'
import { useElementSize } from '@vueuse/core'
import justifiedLayout from 'justified-layout'
import PhotoRow from '@/components/PhotoTimeline/PhotoRow.vue'
import type { PhotoTile } from '@/domain'
import { computeGridWindow, type GridWindow } from '@/domain/gridWindow'

const props = withDefaults(
  defineProps<{
    tiles: PhotoTile[]
    selectedIds?: number[]
    interactive?: 'viewer' | 'grid'
    targetRowHeight?: number
    hasMore?: boolean
    loadingMore?: boolean
    total?: number
  }>(),
  {
    selectedIds: () => [],
    interactive: 'grid',
    targetRowHeight: 220,
    hasMore: true,
    loadingMore: false,
    total: 0,
  },
)

const emit = defineEmits<{
  nearEnd: []
  loadMore: []
  cardClick: [MouseEvent, number]
  select: [number]
  open: [number]
  selectIntent: [intent: 'toggle' | 'range', number]
  cardMenu: [MouseEvent, number]
}>()

const scrollRef = ref<HTMLElement | null>(null)
const { width, height } = useElementSize(scrollRef)
const layoutWidth = computed(() => Math.max(1, width.value - 16))

const layout = computed(() => {
  // 宽度尚未测量时先不排版：否则会用 1px 宽度生成一整份无效布局
  if (props.tiles.length === 0 || width.value <= 0) {
    return { containerHeight: 0, widowCount: 0, boxes: [] }
  }
  const ratios = props.tiles.map((tile) =>
    tile.width && tile.height ? tile.width / tile.height : 4 / 3,
  )
  return justifiedLayout(ratios, {
    containerWidth: layoutWidth.value,
    targetRowHeight: props.targetRowHeight,
    boxSpacing: 6,
    containerPadding: 0,
  })
})

const emptyWindow: GridWindow = { start: 0, end: 0, offset: 0, totalHeight: 0 }
/** 当前需要渲染的 box 区间；区间不变时不换引用，避免滚动时整窗重渲染 */
const gridWindow = shallowRef<GridWindow>(emptyWindow)

function syncGridWindow(): void {
  const el = scrollRef.value
  const next = computeGridWindow({
    boxes: layout.value.boxes,
    scrollTop: el?.scrollTop ?? 0,
    viewportHeight: el?.clientHeight ?? 0,
    containerHeight: layout.value.containerHeight,
  })
  const current = gridWindow.value
  if (
    current.start !== next.start ||
    current.end !== next.end ||
    current.offset !== next.offset ||
    current.totalHeight !== next.totalHeight
  ) {
    gridWindow.value = next
  }
}

const visibleTiles = computed(() => props.tiles.slice(gridWindow.value.start, gridWindow.value.end))

/** 把可见 box 的坐标系平移到 offset 起点，配合 translateY 还原成绝对位置 */
const visibleLayout = computed(() => {
  const { start, end, offset } = gridWindow.value
  const boxes = layout.value.boxes.slice(start, end).map((box) => ({
    left: box.left,
    top: box.top - offset,
    width: box.width,
    height: box.height,
  }))
  const containerHeight = boxes.reduce((bottom, box) => Math.max(bottom, box.top + box.height), 0)
  return { containerHeight, boxes }
})

let lastEmittedLength = -1

function maybeEmitNearEnd(): void {
  const el = scrollRef.value
  if (!el || props.tiles.length === 0 || !props.hasMore) return
  const near = el.scrollTop + el.clientHeight >= el.scrollHeight - 600
  const unfilled = el.scrollHeight <= el.clientHeight + 1
  if ((near || unfilled) && lastEmittedLength !== props.tiles.length) {
    lastEmittedLength = props.tiles.length
    emit('nearEnd')
  }
}

function onScroll(): void {
  syncGridWindow()
  maybeEmitNearEnd()
}

// 布局/视口变化后按最新尺寸重算窗口
watch(layout, syncGridWindow, { flush: 'post', immediate: true })
watch(height, syncGridWindow, { flush: 'post' })

watch(
  () => props.tiles.map((tile) => tile.id).join(','),
  async () => {
    lastEmittedLength = -1
    await nextTick()
    maybeEmitNearEnd()
  },
)

watch(width, async () => {
  await nextTick()
  maybeEmitNearEnd()
})

watch(
  () => props.hasMore,
  async () => {
    lastEmittedLength = -1
    await nextTick()
    maybeEmitNearEnd()
  },
)

onMounted(async () => {
  await nextTick()
  syncGridWindow()
  maybeEmitNearEnd()
})
</script>

<style scoped lang="less">
.justified-media-grid {
  height: 100%;
  overflow: auto;
  padding: 8px;
  box-sizing: border-box;
}

.justified-media-grid__sizer {
  position: relative;
  width: 100%;
}

.justified-media-grid__footer {
  padding: 14px 8px 20px;
  text-align: center;
  font-size: 13px;
  color: #6b7280;
}

.justified-media-grid__more {
  border: 1px solid #d1d5db;
  border-radius: 6px;
  background: transparent;
  color: #374151;
  padding: 5px 14px;
  font-size: 13px;
  cursor: pointer;
}

.justified-media-grid__more:hover {
  border-color: #9ca3af;
  color: #111827;
}
</style>
