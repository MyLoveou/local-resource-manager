<template>
  <section class="stage sm-panel">
    <div class="stage__head">
      <strong class="sm-panel__title">{{ title }}</strong>
      <span class="stage__muted">{{ total }} {{ t('items' /* i18n: 项 */) }}</span>
      <span v-if="selected" class="stage__muted"
        >{{ t('selected' /* i18n: · 已选 */) }} {{ selected }}</span
      >
      <span v-if="searching" class="stage__muted">{{
        t('globalSearch' /* i18n: · 全局搜索 */)
      }}</span>
    </div>

    <div class="stage__tags">
      <button
        v-for="tag in tags"
        :key="tag.key"
        type="button"
        :class="['stage__tag', { 'is-on': picked.has(tag.en), 'is-artist': tag.cat === 'artist' }]"
        :title="`${tag.en}${tag.zh ? ' · ' + tag.zh : ''}`"
        @click="$emit('toggle', tag)"
      >
        <span class="stage__tag-name">{{ tag.zh || tag.en }}</span>
        <em v-if="tag.count" class="stage__tag-count">{{ compact(tag.count) }}</em>
      </button>
      <p v-if="!tags.length" class="stage__muted">
        {{ t('noMatchingTags' /* i18n: 没有匹配的标签 */) }}
      </p>
    </div>

    <footer v-if="remaining > 0" class="stage__more">
      <button type="button" class="stage__more-btn" @click="$emit('more')">
        {{ t('loadMore2' /* i18n: 加载更多（还有 {count}） */, { count: remaining }) }}
      </button>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { compact } from '@/domain/prompts/format'

export interface StageTag {
  key: string
  en: string
  zh: string
  count: number
  cat: string
}

defineProps<{
  title: string
  total: number
  tags: StageTag[]
  picked: Set<string>
  selected: number
  searching: boolean
  remaining: number
}>()

defineEmits<{
  toggle: [tag: StageTag]
  more: []
}>()
</script>

<style scoped lang="less">
/* 列表面板：页头分隔线贴边，内容区自己滚动，因此覆盖 sm-panel 的内边距。 */
.stage {
  gap: 0;
  min-height: 0;
  padding: 0;
  overflow: hidden;
}

.stage__head {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  padding: 9px var(--sm-space-3);
  border-bottom: 1px solid var(--sm-color-border);
}

.stage__muted {
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}

.stage__tags {
  flex: 1;
  overflow: auto;
  padding: var(--sm-space-3);
  display: flex;
  flex-wrap: wrap;
  align-content: flex-start;
  gap: 6px;
}

.stage__tag {
  display: inline-flex;
  align-items: center;
  gap: var(--sm-space-1);
  max-width: 100%;
  border: 1px solid var(--sm-color-border);
  background: transparent;
  border-radius: var(--sm-radius-control);
  padding: 4px 9px;
  font-size: var(--sm-font-base);
  color: inherit;
  cursor: pointer;
}

.stage__tag:hover {
  border-color: var(--sm-color-primary);
}

.stage__tag.is-on {
  border-color: var(--sm-color-primary);
  background: color-mix(in srgb, var(--sm-color-primary) 9%, transparent);
  color: var(--sm-color-primary);
}

.stage__tag.is-artist .stage__tag-name::before {
  content: '@';
  opacity: 0.5;
  margin-right: 1px;
}

.stage__tag-name {
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.stage__tag-count {
  font-style: normal;
  font-size: var(--sm-font-xs);
  opacity: 0.5;
}

.stage__more {
  padding: 6px var(--sm-space-3);
  border-top: 1px solid var(--sm-color-border);
  text-align: center;
}

.stage__more-btn {
  border: none;
  background: transparent;
  color: var(--sm-color-accent);
  font-size: var(--sm-font-sm);
  cursor: pointer;
}
</style>
