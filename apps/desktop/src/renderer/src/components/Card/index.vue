<template>
  <button
    type="button"
    class="resource-card"
    :class="{ 'resource-card--selected': selected }"
    :aria-pressed="selected === undefined ? undefined : selected"
    @click="$emit('click', $event)"
    @keydown.enter.prevent="$emit('open', $event)"
    @keydown.space.prevent="$emit('open', $event)"
    @contextmenu="$emit('menuRequest', $event)"
  >
    <span class="cover">
      <img
        v-if="coverUrl"
        :src="coverUrl"
        :alt="title ?? t('cover' /* i18n: 封面 */)"
        class="cover-img"
        loading="lazy"
        decoding="async"
      />
      <span v-else class="cover-placeholder">
        {{ t('noCover' /* i18n: 无封面 */) }}
      </span>
      <span v-if="badge" class="cover-badge">{{ badge }}</span>
    </span>
    <span class="body">
      <span class="title" :title="title">{{ title }}</span>
    </span>
  </button>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

defineProps<{
  /** 标题 */
  title?: string
  /** 封面 URL */
  coverUrl?: string
  selected?: boolean
  badge?: string
}>()

defineEmits<{
  click: [MouseEvent]
  /** 键盘激活（Enter/Space），把修饰键一并交给父层判定打开还是多选 */
  open: [event: KeyboardEvent]
  /** 右键/菜单键请求由资源浏览器统一判定是否打开菜单。 */
  menuRequest: [MouseEvent]
}>()
</script>

<style scoped lang="less">
.resource-card {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
  padding: 0;
  overflow: hidden;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-raised);
  color: var(--sm-color-text);
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition:
    border-color 120ms ease,
    background-color 120ms ease;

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

  .cover {
    position: relative;
    display: block;
    flex: 0 0 auto;
    aspect-ratio: 3 / 4;
    overflow: hidden;
    background: var(--sm-color-bg-muted);
  }

  .cover-img {
    position: absolute;
    inset: 0;
    display: block;
    width: 100%;
    height: 100%;
    object-fit: cover;
  }

  .cover-placeholder {
    display: flex;
    align-items: center;
    justify-content: center;
    height: 100%;
    padding: 8px;
    color: var(--sm-color-text-muted);
    font-size: var(--sm-font-xs);
    text-align: center;
  }

  .cover-badge {
    position: absolute;
    top: 6px;
    right: 6px;
    padding: 3px 6px;
    border-radius: var(--sm-radius-sm);
    background: var(--sm-color-overlay-badge);
    color: var(--sm-color-on-media);
    font-size: var(--sm-font-xs);
    line-height: 1;
    letter-spacing: 0.02em;
  }

  .body {
    display: block;
    padding: 9px 10px 10px;
    min-width: 0;
  }

  .title {
    display: block;
    overflow: hidden;
    color: var(--sm-color-text);
    font-size: var(--sm-font-base);
    line-height: var(--sm-line-tight);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  &--selected .title {
    color: var(--sm-color-primary);
    font-weight: 600;
  }
}
</style>
