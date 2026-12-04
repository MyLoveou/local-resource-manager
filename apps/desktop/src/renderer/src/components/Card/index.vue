<template>
  <n-card
    hoverable
    size="small"
    class="resource-card"
    :class="{ 'resource-card--selected': selected }"
    :content-style="{ padding: '8px 10px' }"
    @click="(e: MouseEvent) => $emit('click', e)"
  >
    <template #cover>
      <div class="cover">
        <img
          v-if="coverUrl"
          :src="coverUrl"
          :alt="title ?? t('cover' /* i18n: 封面 */)"
          class="cover-img"
          loading="lazy"
          decoding="async"
        />
        <div v-else class="cover-placeholder">
          {{ t('noCover' /* i18n: 无封面 */) }}
        </div>
        <span v-if="badge" class="cover-badge">{{ badge }}</span>
      </div>
    </template>
    <div class="title" :title="title">
      {{ title }}
    </div>
  </n-card>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { NCard } from 'naive-ui'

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
}>()
</script>

<style scoped lang="less">
.resource-card {
  width: 100%;
  overflow: hidden;

  &--selected {
    outline: 2px solid var(--sm-color-accent);
    outline-offset: -2px;
  }

  .cover {
    position: relative;
    aspect-ratio: 3 / 4;
    background: var(--n-color-embedded, #f5f5f5);
  }

  .cover-badge {
    position: absolute;
    top: 6px;
    right: 6px;
    font-size: 11px;
    line-height: 1;
    padding: 3px 6px;
    border-radius: 4px;
    background: rgba(37, 99, 235, 0.92);
    color: #fff;
  }

  .cover-img {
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
    color: var(--n-text-color-3, #999);
    font-size: 12px;
  }

  .title {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-size: 13px;
    line-height: 1.4;
    text-align: left;
  }
}
</style>
