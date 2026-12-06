<template>
  <n-popover trigger="click" placement="bottom-end" style="width: 260px">
    <template #trigger>
      <n-button size="small" quaternary>
        {{ t('comicBookmarks' /* i18n: 书签 */) }}
        <span v-if="bookmarks.length">({{ bookmarks.length }})</span>
      </n-button>
    </template>
    <div class="comic-bookmarks">
      <div class="comic-bookmarks__head">
        <span>{{ t('comicBookmarks' /* i18n: 书签 */) }}</span>
        <n-button size="tiny" :loading="busy" @click="emit('toggle')">
          {{
            current
              ? t('comicRemoveBookmark' /* i18n: 取消当前页书签 */)
              : t('comicAddBookmark' /* i18n: 收藏当前页 */)
          }}
        </n-button>
      </div>
      <p v-if="!bookmarks.length" class="comic-bookmarks__empty">
        {{ t('comicNoBookmarks' /* i18n: 还没有书签 */) }}
      </p>
      <div
        v-for="item in bookmarks"
        :key="item.id"
        class="comic-bookmarks__row"
        @click="emit('select', item.page)"
      >
        <span>{{ t('comicBookmarkPage' /* i18n: 第 {page} 页 */, { page: item.page + 1 }) }}</span>
        <button
          type="button"
          class="comic-bookmarks__remove"
          :aria-label="t('comicRemoveBookmark' /* i18n: 取消当前页书签 */)"
          @click.stop="emit('remove', item.id)"
        >
          ×
        </button>
      </div>
    </div>
  </n-popover>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NPopover } from 'naive-ui'
import { useI18n } from 'vue-i18n'
import type { ComicBookmark } from '@/hooks/useComic'

const props = defineProps<{
  bookmarks: ComicBookmark[]
  currentPage: number
  busy: boolean
}>()
const emit = defineEmits<{
  toggle: []
  remove: [bookmarkId: number]
  select: [page: number]
}>()
const { t } = useI18n()
const current = computed(() => props.bookmarks.find((item) => item.page === props.currentPage))
</script>

<style scoped>
.comic-bookmarks {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.comic-bookmarks__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 4px;
  color: var(--sm-color-text);
  font-size: var(--sm-font-sm);
}

.comic-bookmarks__empty {
  margin: 4px 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}

.comic-bookmarks__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 4px 6px;
  border-radius: var(--sm-radius-control);
  color: var(--sm-color-text);
  font-size: var(--sm-font-xs);
  cursor: pointer;

  &:hover {
    background: var(--sm-color-bg-muted);
  }
}

.comic-bookmarks__remove {
  padding: 0 4px;
  color: var(--sm-color-text-muted);
  background: none;
  border: 0;
  cursor: pointer;

  &:hover {
    color: var(--sm-color-danger);
  }
}
</style>
