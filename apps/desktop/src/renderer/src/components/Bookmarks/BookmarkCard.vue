<template>
  <article class="bookmark-card" :class="{ 'is-selected': selected }">
    <n-checkbox :checked="selected" @update:checked="emit('toggle', item.id, $event)" />
    <div class="bookmark-card__head">
      <BookmarkIcon :id="item.id" :title="item.title" />
      <strong class="bookmark-card__title" :title="item.title">{{ item.title }}</strong>
    </div>
    <p class="bookmark-card__url" :title="item.url">{{ item.url }}</p>
    <n-tag v-if="item.folder" size="small">{{ item.folder }}</n-tag>
    <div class="bookmark-card__actions">
      <n-button size="tiny" @click="emit('open', item.url)">{{
        t('open' /* i18n: 打开 */)
      }}</n-button>
      <n-button size="tiny" @click="emit('edit', item)">{{ t('edit' /* i18n: 编辑 */) }}</n-button>
      <n-popconfirm @positive-click="emit('remove', item.id)">
        <template #trigger>
          <n-button size="tiny" quaternary type="error">{{
            t('delete' /* i18n: 删除 */)
          }}</n-button>
        </template>
        {{ t('bookmarkRemove' /* i18n: 删除此书签？ */) }}
      </n-popconfirm>
    </div>
  </article>
</template>

<script setup lang="ts">
import { NButton, NCheckbox, NPopconfirm, NTag } from 'naive-ui'
import { useI18n } from 'vue-i18n'
import BookmarkIcon from '@/components/Bookmarks/BookmarkIcon.vue'
import type { Bookmark } from '@/hooks/useBookmarks'

defineProps<{ item: Bookmark; selected: boolean }>()
const { t } = useI18n()
const emit = defineEmits<{
  toggle: [id: number, checked: boolean]
  open: [url: string]
  edit: [item: Bookmark]
  remove: [id: number]
}>()
</script>

<style scoped lang="less">
.bookmark-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  padding: 12px;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-lg);
  background: var(--sm-color-bg-surface);
  transition: border-color 0.15s ease;

  &:hover {
    border-color: var(--sm-color-primary);
  }

  &.is-selected {
    border-color: var(--sm-color-primary);
    background: var(--sm-color-bg-muted);
  }
}

.bookmark-card__head {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.bookmark-card__title {
  overflow: hidden;
  font-size: var(--sm-font-base);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.bookmark-card__url {
  margin: 0;
  overflow: hidden;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.bookmark-card__actions {
  display: flex;
  gap: 4px;
  margin-top: auto;
}
</style>
