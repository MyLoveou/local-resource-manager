<template>
  <n-popover trigger="click" placement="bottom-end" style="width: 320px">
    <template #trigger>
      <n-button size="small" quaternary>
        {{ t('comicBookmarks' /* i18n: 书签 */) }}
        <span v-if="bookmarks.length">({{ bookmarks.length }})</span>
      </n-button>
    </template>
    <div class="comic-bookmarks">
      <ComicChapterPanel
        :chapters="chapters"
        :volume-covers="volumeCovers"
        :total-pages="totalPages"
        :busy="busy"
        :split-hint="splitHint"
        :page-url="pageUrl"
        @select="(page: number) => emit('select', page)"
        @add-chapter="
          (title: string, startPage: number, endPage: number, volume: number | null) =>
            emit('add-chapter', title, startPage, endPage, volume)
        "
        @remove-chapter="(chapterId: number) => emit('remove-chapter', chapterId)"
        @auto-split="(chunkSize: number | null) => emit('auto-split', chunkSize)"
        @set-volume-cover="(volume: number) => emit('set-volume-cover', volume)"
        @clear-volume-cover="(volume: number) => emit('clear-volume-cover', volume)"
      />

      <div class="comic-bookmarks__head comic-bookmarks__head--notes">
        <span>
          {{ t('comicCurrentPageNote' /* i18n: 当前页笔记 */) }} ·
          {{ t('comicBookmarkPage' /* i18n: 第 {page} 页 */, { page: currentPage + 1 }) }}
        </span>
      </div>
      <n-input
        v-model:value="noteDraft"
        type="textarea"
        size="small"
        :autosize="{ minRows: 2, maxRows: 4 }"
        :maxlength="200"
        show-count
        :placeholder="t('comicNotePlaceholder' /* i18n: 写下这一页的备注… */)"
      />
      <div class="comic-bookmarks__note-actions">
        <n-button size="tiny" :loading="busy" :disabled="!noteDirty" @click="saveCurrentNote">
          {{ t('save' /* i18n: 保存 */) }}
        </n-button>
        <n-button
          v-if="noteDraft.trim()"
          size="tiny"
          quaternary
          :disabled="busy"
          @click="clearCurrentNote"
        >
          {{ t('comicClearNote' /* i18n: 清空 */) }}
        </n-button>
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
        <div class="comic-bookmarks__item">
          <span class="comic-bookmarks__page">
            {{ t('comicBookmarkPage' /* i18n: 第 {page} 页 */, { page: item.page + 1 }) }}
          </span>
          <div v-if="editingId === item.id" class="comic-bookmarks__edit" @click.stop>
            <n-input
              v-model:value="editingDraft"
              type="textarea"
              size="tiny"
              :autosize="{ minRows: 1, maxRows: 3 }"
              :maxlength="200"
              :placeholder="t('comicNotePlaceholder' /* i18n: 写下这一页的备注… */)"
            />
            <div class="comic-bookmarks__edit-actions">
              <n-button size="tiny" :loading="busy" @click="saveEdit">
                {{ t('save' /* i18n: 保存 */) }}
              </n-button>
              <n-button
                v-if="item.note"
                size="tiny"
                quaternary
                :disabled="busy"
                @click="clearEdit(item)"
              >
                {{ t('comicClearNote' /* i18n: 清空 */) }}
              </n-button>
              <n-button size="tiny" quaternary @click="cancelEdit">
                {{ t('cancel' /* i18n: 取消 */) }}
              </n-button>
            </div>
          </div>
          <p v-else-if="item.note" class="comic-bookmarks__note">{{ item.note }}</p>
        </div>
        <div v-if="editingId !== item.id" class="comic-bookmarks__actions" @click.stop>
          <button
            type="button"
            class="comic-bookmarks__action"
            :aria-label="t('comicEditNote' /* i18n: 编辑笔记 */)"
            @click="startEdit(item)"
          >
            {{ t('comicEditNote' /* i18n: 编辑笔记 */) }}
          </button>
          <button
            type="button"
            class="comic-bookmarks__remove"
            :aria-label="t('comicRemoveBookmark' /* i18n: 取消当前页书签 */)"
            @click="emit('remove', item.id)"
          >
            ×
          </button>
        </div>
      </div>
    </div>
  </n-popover>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { NButton, NInput, NPopover } from 'naive-ui'
import { useI18n } from 'vue-i18n'
import ComicChapterPanel from '@/components/ComicChapterPanel/index.vue'
import { normalizeComicNote } from '@/domain/comicReading'
import type { ComicBookmark, ComicChapter, ComicVolumeCover } from '@/hooks/useComic'

const props = defineProps<{
  bookmarks: ComicBookmark[]
  chapters: ComicChapter[]
  volumeCovers: ComicVolumeCover[]
  totalPages: number
  currentPage: number
  busy: boolean
  splitHint: string
  pageUrl: (fileId: number) => string
}>()
const emit = defineEmits<{
  toggle: []
  remove: [bookmarkId: number]
  select: [page: number]
  'add-chapter': [title: string, startPage: number, endPage: number, volume: number | null]
  'remove-chapter': [chapterId: number]
  'auto-split': [chunkSize: number | null]
  'set-volume-cover': [volume: number]
  'clear-volume-cover': [volume: number]
  'save-note': [note: string]
  'update-note': [bookmarkId: number, note: string | null]
}>()
const { t } = useI18n()
const current = computed(() => props.bookmarks.find((item) => item.page === props.currentPage))
const noteDraft = ref(current.value?.note ?? '')
const editingId = ref<number | null>(null)
const editingDraft = ref('')

const normalizedDraft = computed(() => normalizeComicNote(noteDraft.value))
const noteDirty = computed(() => normalizedDraft.value !== (current.value?.note ?? null))

watch(
  () => [props.currentPage, current.value?.note] as const,
  () => {
    noteDraft.value = current.value?.note ?? ''
  },
)
watch(
  () => props.bookmarks.map((item) => item.id),
  (ids) => {
    if (editingId.value !== null && !ids.includes(editingId.value)) cancelEdit()
  },
)

function saveCurrentNote(): void {
  emit('save-note', noteDraft.value)
}

function clearCurrentNote(): void {
  noteDraft.value = ''
  emit('save-note', '')
}

function startEdit(item: ComicBookmark): void {
  editingId.value = item.id
  editingDraft.value = item.note ?? ''
}

function cancelEdit(): void {
  editingId.value = null
  editingDraft.value = ''
}

function saveEdit(): void {
  if (editingId.value === null) return
  emit('update-note', editingId.value, normalizeComicNote(editingDraft.value))
  cancelEdit()
}

function clearEdit(item: ComicBookmark): void {
  emit('update-note', item.id, null)
  cancelEdit()
}
</script>

<style scoped>
.comic-bookmarks {
  display: flex;
  flex-direction: column;
  gap: 4px;
  max-height: 72vh;
  overflow-y: auto;
}

.comic-bookmarks__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 4px;
  color: var(--sm-color-text);
  font-size: var(--sm-font-sm);
}

.comic-bookmarks__head--notes {
  margin-top: 8px;
  padding-top: 6px;
  border-top: 1px solid var(--sm-color-border);
}

.comic-bookmarks__note-actions {
  display: flex;
  align-items: center;
  gap: 4px;
  margin: 4px 0 6px;
}

.comic-bookmarks__empty {
  margin: 4px 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}

.comic-bookmarks__row {
  display: flex;
  align-items: flex-start;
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

.comic-bookmarks__item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  flex: 1;
}

.comic-bookmarks__page {
  color: var(--sm-color-text);
}

.comic-bookmarks__note {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  line-height: 1.4;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.comic-bookmarks__edit {
  display: flex;
  flex-direction: column;
  gap: 4px;
  cursor: auto;
}

.comic-bookmarks__edit-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.comic-bookmarks__actions {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

.comic-bookmarks__action {
  padding: 0 4px;
  border: 0;
  background: none;
  color: var(--sm-color-accent);
  font-size: var(--sm-font-xs);
  cursor: pointer;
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
