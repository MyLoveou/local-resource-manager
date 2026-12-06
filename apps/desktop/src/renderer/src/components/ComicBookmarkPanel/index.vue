<template>
  <n-popover trigger="click" placement="bottom-end" style="width: 260px">
    <template #trigger>
      <n-button size="small" quaternary>
        {{ t('comicBookmarks' /* i18n: 书签 */) }}
        <span v-if="bookmarks.length">({{ bookmarks.length }})</span>
      </n-button>
    </template>
    <div class="comic-bookmarks">
      <div class="comic-bookmarks__section">
        <span>{{ t('comicChapters' /* i18n: 章节 */) }}</span>
      </div>
      <div class="comic-chapters__form">
        <n-input-number
          v-model:value="chapterVolume"
          size="tiny"
          :min="1"
          :placeholder="t('comicVolume' /* i18n: 卷 */)"
          style="width: 54px"
        />
        <n-input
          v-model:value="chapterTitle"
          size="tiny"
          style="width: 100%"
          :placeholder="t('comicChapterTitle' /* i18n: 章节名 */)"
        />
        <n-input-number
          v-model:value="chapterStart"
          size="tiny"
          :min="1"
          :max="totalPages"
          style="width: 72px"
        />
        <n-input-number
          v-model:value="chapterEnd"
          size="tiny"
          :min="1"
          :max="totalPages"
          style="width: 72px"
        />
        <n-button size="tiny" :disabled="!chapterTitle.trim()" @click="addChapter">
          {{ t('comicAddChapter' /* i18n: 新建章节 */) }}
        </n-button>
      </div>
      <p v-if="!chapters.length" class="comic-bookmarks__empty">
        {{ t('comicNoChapters' /* i18n: 还没有章节 */) }}
      </p>
      <div
        v-for="chapter in chapters"
        :key="chapter.id"
        class="comic-bookmarks__row"
        @click="emit('select', chapter.startPage)"
      >
        <span>
          <em v-if="chapter.volume" class="comic-bookmarks__range">
            {{ t('comicVolumeShort' /* i18n: 第 {volume} 卷 ·  */, { volume: chapter.volume }) }}
          </em>
          {{ chapter.title }}
          <em class="comic-bookmarks__range"
            >{{ chapter.startPage + 1 }}–{{ chapter.endPage + 1 }}</em
          >
        </span>
        <button
          type="button"
          class="comic-bookmarks__remove"
          :aria-label="t('comicRemoveChapter' /* i18n: 删除章节 */)"
          @click.stop="emit('remove-chapter', chapter.id)"
        >
          ×
        </button>
      </div>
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
import { computed, ref } from 'vue'
import { NButton, NInput, NInputNumber, NPopover } from 'naive-ui'
import { useI18n } from 'vue-i18n'
import type { ComicBookmark, ComicChapter } from '@/hooks/useComic'

const props = defineProps<{
  bookmarks: ComicBookmark[]
  chapters: ComicChapter[]
  totalPages: number
  currentPage: number
  busy: boolean
}>()
const emit = defineEmits<{
  toggle: []
  remove: [bookmarkId: number]
  select: [page: number]
  'add-chapter': [title: string, startPage: number, endPage: number, volume: number | null]
  'remove-chapter': [chapterId: number]
}>()
const { t } = useI18n()
const current = computed(() => props.bookmarks.find((item) => item.page === props.currentPage))
const chapterTitle = ref('')
const chapterVolume = ref<number | null>(null)
const chapterStart = ref(1)
const chapterEnd = ref(1)

function addChapter(): void {
  const title = chapterTitle.value.trim()
  if (!title) return
  const start = Math.min(chapterStart.value, chapterEnd.value) - 1
  const end = Math.max(chapterStart.value, chapterEnd.value) - 1
  emit('add-chapter', title, start, end, chapterVolume.value)
  chapterTitle.value = ''
}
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

.comic-bookmarks__section {
  margin: 6px 0 2px;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}

.comic-chapters__form {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
  margin-bottom: 4px;
}

.comic-bookmarks__range {
  margin-left: 4px;
  color: var(--sm-color-text-muted);
  font-style: normal;
  font-size: var(--sm-font-xs);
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
