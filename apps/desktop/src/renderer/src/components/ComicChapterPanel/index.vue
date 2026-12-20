<template>
  <div class="comic-chapters">
    <div class="comic-chapters__section">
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
    <div class="comic-chapters__auto">
      <n-input-number
        v-model:value="chunkSize"
        size="tiny"
        :min="1"
        :max="totalPages || 1"
        :placeholder="t('comicAutoSplitPagesPlaceholder' /* i18n: 每 N 页 */)"
        style="width: 96px"
      />
      <n-button size="tiny" :loading="busy" @click="autoSplit">
        {{ t('comicAutoSplit' /* i18n: 自动拆章 */) }}
      </n-button>
    </div>
    <p v-if="splitHint" class="comic-chapters__hint" role="status">{{ splitHint }}</p>
    <p v-if="!chapters.length" class="comic-chapters__empty">
      {{ t('comicNoChapters' /* i18n: 还没有章节 */) }}
    </p>
    <div
      v-for="group in groups"
      :key="group.volume === null ? 'none' : group.volume"
      class="comic-chapters__group"
    >
      <div v-if="group.volume !== null" class="comic-chapters__volume">
        <img
          v-if="group.cover"
          class="comic-chapters__cover"
          :src="pageUrl(group.cover.fileId)"
          :alt="t('comicVolumeCoverAlt' /* i18n: 第 {volume} 卷封面 */, { volume: group.volume })"
          loading="lazy"
          decoding="async"
        />
        <div v-else class="comic-chapters__cover comic-chapters__cover--empty" aria-hidden="true" />
        <div class="comic-chapters__volume-meta">
          <strong>{{
            t('comicVolumeGroup' /* i18n: 第 {volume} 卷 */, { volume: group.volume })
          }}</strong>
          <span class="comic-chapters__muted">
            {{
              t('comicVolumeChapterCount' /* i18n: {count} 章 */, { count: group.chapters.length })
            }}
          </span>
        </div>
        <div class="comic-chapters__volume-actions">
          <n-button
            size="tiny"
            secondary
            :disabled="busy"
            :title="t('comicSetVolumeCoverHint' /* i18n: 把当前页设为该卷封面 */)"
            @click="emit('set-volume-cover', group.volume)"
          >
            {{ t('comicSetVolumeCover' /* i18n: 设为卷封面 */) }}
          </n-button>
          <n-button
            v-if="group.cover?.explicit"
            size="tiny"
            quaternary
            :disabled="busy"
            @click="emit('clear-volume-cover', group.volume)"
          >
            {{ t('comicClearVolumeCover' /* i18n: 恢复默认 */) }}
          </n-button>
        </div>
      </div>
      <div
        v-for="chapter in group.chapters"
        :key="chapter.id"
        class="comic-chapters__row"
        @click="emit('select', chapter.startPage)"
      >
        <span class="comic-chapters__name">
          {{ chapter.title }}
          <em class="comic-chapters__range"
            >{{ chapter.startPage + 1 }}–{{ chapter.endPage + 1 }}</em
          >
        </span>
        <button
          type="button"
          class="comic-chapters__remove"
          :aria-label="t('comicRemoveChapter' /* i18n: 删除章节 */)"
          @click.stop="emit('remove-chapter', chapter.id)"
        >
          ×
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { NButton, NInput, NInputNumber } from 'naive-ui'
import { useI18n } from 'vue-i18n'
import { groupChaptersByVolume } from '@/domain/comicReading'
import type { ComicChapter, ComicVolumeCover } from '@/hooks/useComic'

const props = defineProps<{
  chapters: ComicChapter[]
  volumeCovers: ComicVolumeCover[]
  totalPages: number
  busy: boolean
  splitHint: string
  pageUrl: (fileId: number) => string
}>()
const emit = defineEmits<{
  select: [page: number]
  'add-chapter': [title: string, startPage: number, endPage: number, volume: number | null]
  'remove-chapter': [chapterId: number]
  'auto-split': [chunkSize: number | null]
  'set-volume-cover': [volume: number]
  'clear-volume-cover': [volume: number]
}>()
const { t } = useI18n()
const groups = computed(() => groupChaptersByVolume(props.chapters, props.volumeCovers))
const chapterTitle = ref('')
const chapterVolume = ref<number | null>(null)
const chapterStart = ref(1)
const chapterEnd = ref(1)
const chunkSize = ref<number | null>(null)

function addChapter(): void {
  const title = chapterTitle.value.trim()
  if (!title) return
  const start = Math.min(chapterStart.value, chapterEnd.value) - 1
  const end = Math.max(chapterStart.value, chapterEnd.value) - 1
  emit('add-chapter', title, start, end, chapterVolume.value)
  chapterTitle.value = ''
}

function autoSplit(): void {
  emit('auto-split', chunkSize.value && chunkSize.value > 0 ? chunkSize.value : null)
}
</script>

<style scoped lang="less">
.comic-chapters {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.comic-chapters__section {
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

.comic-chapters__auto {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-bottom: 4px;
}

.comic-chapters__hint {
  margin: 2px 0 4px;
  color: var(--sm-color-accent);
  font-size: var(--sm-font-xs);
  line-height: 1.4;
}

.comic-chapters__empty {
  margin: 4px 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}

.comic-chapters__group + .comic-chapters__group {
  border-top: 1px solid var(--sm-color-border);
  padding-top: 4px;
  margin-top: 2px;
}

.comic-chapters__volume {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 0;
}

.comic-chapters__cover {
  width: 36px;
  height: 48px;
  flex: 0 0 36px;
  object-fit: cover;
  border-radius: var(--sm-radius-sm);
  background: var(--sm-color-bg-muted);
}

.comic-chapters__cover--empty {
  display: block;
}

.comic-chapters__volume-meta {
  display: flex;
  flex-direction: column;
  min-width: 0;
  flex: 1;
  color: var(--sm-color-text);
  font-size: var(--sm-font-xs);
}

.comic-chapters__muted {
  color: var(--sm-color-text-muted);
}

.comic-chapters__volume-actions {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
}

.comic-chapters__row {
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

.comic-chapters__name {
  min-width: 0;
  overflow-wrap: anywhere;
}

.comic-chapters__range {
  margin-left: 4px;
  color: var(--sm-color-text-muted);
  font-style: normal;
  font-size: var(--sm-font-xs);
}

.comic-chapters__remove {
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
