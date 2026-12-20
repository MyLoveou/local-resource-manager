<template>
  <div class="photo-row" :style="{ height: `${layout.containerHeight}px` }">
    <button
      v-for="(photo, index) in photos"
      :key="photo.id"
      type="button"
      class="photo-tile"
      :class="{ 'photo-tile--selected': selectedIds.includes(photo.id) }"
      :style="boxStyle(layout.boxes[index])"
      :aria-label="photo.title || t('photos2' /* i18n: 照片 */)"
      @click="onClick($event, photo.id)"
      @dblclick="onDblClick($event, photo.id)"
      @keydown.enter.prevent="onKeyActivate($event, photo.id)"
      @keydown.space.prevent="onKeyActivate($event, photo.id)"
      @contextmenu="$emit('menuRequest', $event, photo.id)"
    >
      <img
        v-if="photo.thumbnailPath"
        :src="resolveCardImageUrl({ thumbnailPath: photo.thumbnailPath, updatedAt: photo.takenAt })"
        :alt="photo.title || t('photos2' /* i18n: 照片 */)"
        class="photo-tile__img"
        loading="lazy"
        decoding="async"
        draggable="false"
      />
      <span v-else class="photo-tile__img photo-tile__img--empty">{{
        t('noThumbnail' /* i18n: 无缩略图 */)
      }}</span>
      <span v-if="photo.kind === 'video' && photo.duration" class="photo-tile__duration">{{
        durationLabel(photo.duration)
      }}</span>
      <span class="photo-tile__overlay">
        <span v-if="photo.takenAt" class="photo-tile__time">{{ timeLabel(photo.takenAt) }}</span>
        <span class="photo-tile__title">{{ photo.title }}</span>
      </span>
    </button>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { resolveCardImageUrl } from '@/infrastructure/http'
import { resolveSelectionIntent, type PhotoTile } from '@/domain'

const props = withDefaults(
  defineProps<{
    photos: PhotoTile[]
    layout: {
      containerHeight: number
      boxes: { left: number; top: number; width: number; height: number }[]
    }
    selectedIds?: number[]
    interactive?: 'viewer' | 'grid'
  }>(),
  {
    selectedIds: () => [],
    interactive: 'viewer',
  },
)

const emit = defineEmits<{
  select: [id: number]
  open: [id: number]
  cardClick: [event: MouseEvent, id: number]
  /** Shift / Ctrl-Cmd 触发的多选意图，交给父层按鼠标规则处理 */
  selectIntent: [intent: 'toggle' | 'range', id: number]
  menuRequest: [event: MouseEvent, id: number]
}>()

function onClick(event: MouseEvent, id: number): void {
  if (props.interactive === 'grid') emit('cardClick', event, id)
  else emit('select', id)
}

function onDblClick(event: MouseEvent, id: number): void {
  if (props.interactive === 'grid') return
  emit('open', id)
}

/**
 * 键盘激活（WCAG 2.1.1-A）：无修饰键走与双击相同的 `open` 路径；
 * Shift / Ctrl-Cmd 则按 `resolveSelectionIntent` 转成多选意图，与鼠标 ctrl/shift 行为对齐。
 * 瓦片本身是 `<button>`，已有可用名称（aria-label）与可见焦点环，故不再补 tabindex/role。
 */
function onKeyActivate(event: KeyboardEvent, id: number): void {
  const intent = resolveSelectionIntent(event)
  if (intent === 'open') {
    emit('open', id)
    return
  }
  emit('selectIntent', intent, id)
}

function boxStyle(box: {
  left: number
  top: number
  width: number
  height: number
}): Record<string, string> {
  return {
    left: `${box.left}px`,
    top: `${box.top}px`,
    width: `${box.width}px`,
    height: `${box.height}px`,
  }
}

function timeLabel(takenAt: string): string {
  const time = takenAt.slice(11, 16)
  return time || ''
}

function durationLabel(seconds: number): string {
  const total = Math.max(0, Math.round(seconds))
  const minutes = Math.floor(total / 60)
  const rest = total % 60
  return `${minutes}:${String(rest).padStart(2, '0')}`
}
</script>

<style scoped lang="less">
.photo-row {
  position: relative;
  width: 100%;
}

.photo-tile {
  position: absolute;
  overflow: hidden;
  padding: 0;
  border: 0;
  border-radius: 6px;
  background: var(--sm-color-bg-muted);
  cursor: pointer;
}

.photo-tile--selected {
  outline: 2px solid var(--sm-color-primary);
  outline-offset: -2px;
}

/* 键盘聚焦环：与 global.css 的 :focus-visible 保持一致，选中态下也不被覆盖 */
.photo-tile:focus-visible {
  z-index: 1;
  outline: 2px solid var(--sm-color-primary);
  outline-offset: 2px;
  box-shadow: 0 0 0 4px var(--sm-color-focus-ring);
}

.photo-tile__img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.photo-tile__img--empty {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  color: var(--sm-color-text-muted);
}

.photo-tile__overlay {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  align-items: baseline;
  gap: 6px;
  padding: 14px 8px 6px;
  color: #fff;
  font-size: 12px;
  text-align: left;
  background: linear-gradient(transparent, rgba(0, 0, 0, 0.55));
  opacity: 0;
  transition: opacity 0.15s ease;
}

.photo-tile:hover .photo-tile__overlay,
.photo-tile:focus-visible .photo-tile__overlay {
  opacity: 1;
}

.photo-tile__time {
  flex-shrink: 0;
  opacity: 0.9;
}

.photo-tile__duration {
  position: absolute;
  right: 6px;
  bottom: 6px;
  padding: 1px 5px;
  border-radius: 4px;
  background: rgba(0, 0, 0, 0.6);
  color: #fff;
  font-size: 11px;
}

.photo-tile__title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
