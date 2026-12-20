<template>
  <div class="comic">
    <header class="comic__bar">
      <n-button size="small" quaternary @click="back">
        ‹
        {{
          collectionId !== null
            ? t('comicBackToCollection' /* i18n: 返回合集 */)
            : t('backToLibrary' /* i18n: 返回资源库 */)
        }}
      </n-button>
      <strong class="comic__title" :title="book?.title">{{
        book?.title || t('comicReader' /* i18n: 漫画阅读 */)
      }}</strong>
      <div class="comic__spacer" />
      <n-button size="small" quaternary :disabled="sideDisabled(-1)" @click="sideStep(-1)">
        ‹
      </n-button>
      <span class="comic__position"> {{ total ? current + 1 : 0 }} / {{ total }} </span>
      <n-button size="small" quaternary :disabled="sideDisabled(1)" @click="sideStep(1)">
        ›
      </n-button>
      <div class="comic__group">
        <button
          v-for="item in modes"
          :key="item.value"
          type="button"
          class="comic__seg"
          :class="{ 'is-active': mode === item.value }"
          @click="setMode(item.value)"
        >
          {{ item.label }}
        </button>
      </div>
      <n-select
        v-model:value="fit"
        size="small"
        class="comic__fit"
        :options="fitOptions"
        :consistent-menu-width="false"
      />
      <n-button
        size="small"
        quaternary
        :title="
          direction === 'rtl'
            ? t('leftToRight' /* i18n: 从左往右 */)
            : t('rightToLeft' /* i18n: 从右往左 */)
        "
        @click="toggleDirection"
      >
        {{ direction === 'rtl' ? '←' : '→' }}
      </n-button>
      <n-button size="small" quaternary @click="toggleThumbs">
        {{ t('thumbnails' /* i18n: 页面缩略图 */) }}
      </n-button>
      <ComicBookmarkPanel
        :bookmarks="book?.bookmarks ?? []"
        :chapters="book?.chapters ?? []"
        :volume-covers="book?.volumeCovers ?? []"
        :total-pages="book?.pages.length ?? 0"
        :current-page="current"
        :busy="bookmarkBusy"
        :split-hint="splitHint"
        :page-url="coverUrl"
        @toggle="toggleCurrentBookmark"
        @remove="removeBookmarkItem"
        @select="go"
        @add-chapter="addChapterItem"
        @remove-chapter="removeChapterItem"
        @auto-split="autoSplitItem"
        @set-volume-cover="setVolumeCoverItem"
        @clear-volume-cover="clearVolumeCoverItem"
        @save-note="saveCurrentNote"
        @update-note="updateBookmarkNoteItem"
      />
      <n-button size="small" quaternary @click="toggleFullscreen">
        {{
          fullscreen ? t('exitFullscreen' /* i18n: 退出全屏 */) : t('fullscreen' /* i18n: 全屏 */)
        }}
      </n-button>
    </header>

    <div v-if="inCollection" class="comic__collection" role="status">
      <span class="comic__collection-progress">
        {{
          t('comicCollectionProgress' /* i18n: 合集连读 · 第 {index} / {count} 本 */, {
            index: collectionPosition + 1,
            count: collectionCount,
          })
        }}
      </span>
      <span v-if="atBookEnd" class="comic__collection-done">
        {{ t('comicCollectionBookDone' /* i18n: 已读完本书 */) }}
      </span>
      <n-button
        v-if="nextComicEntry"
        size="tiny"
        :type="atBookEnd ? 'primary' : 'default'"
        @click="openNext"
      >
        {{
          t('comicCollectionNext' /* i18n: 下一本：{title} */, {
            title: nextComicEntry.title,
          })
        }}
      </n-button>
      <span v-else-if="collectionAtLast && atBookEnd" class="comic__collection-done">
        {{ t('comicCollectionLastDone' /* i18n: 已是合集最后一本 */) }}
      </span>
      <button type="button" class="comic__link" @click="backToCollection">
        {{ t('comicBackToCollection' /* i18n: 返回合集 */) }}
      </button>
    </div>

    <div v-if="total > 1" class="comic__slider">
      <n-slider v-model:value="current" :min="0" :max="total - 1" :step="1" :tooltip="false" />
    </div>

    <div v-if="restoredFrom > 0" class="comic__resume">
      <span>
        {{ t('comicResumed' /* i18n: 已恢复到第 {page} 页 */, { page: restoredFrom }) }}
      </span>
      <button type="button" class="comic__link" @click="restart">
        {{ t('startFromBeginning' /* i18n: 从头开始 */) }}
      </button>
      <button type="button" class="comic__link" @click="dismissResume">
        {{ t('dismiss' /* i18n: 关闭 */) }}
      </button>
    </div>

    <div class="comic__body">
      <aside
        v-if="thumbsOpen"
        class="comic__thumbs"
        :aria-label="t('thumbnails' /* i18n: 页面缩略图 */)"
      >
        <button
          v-for="page in book?.pages ?? []"
          :key="page.index"
          type="button"
          class="comic__thumb"
          :class="{ 'is-active': page.index === current }"
          :title="`${page.index + 1} / ${total}`"
          @click="go(page.index)"
        >
          <img
            :src="pageUrl(resourceId, page.fileId)"
            :alt="`${page.index + 1}`"
            loading="lazy"
            decoding="async"
          />
          <span>{{ page.index + 1 }}</span>
        </button>
      </aside>

      <main ref="viewport" class="comic__viewport" @scroll="onScroll">
        <div v-if="loading" class="comic__state"><n-spin size="small" /></div>
        <div v-else-if="error" class="comic__state">
          <p>{{ error }}</p>
          <n-button size="small" @click="reload">{{ t('retry' /* i18n: 重试 */) }}</n-button>
        </div>
        <div v-else-if="!total" class="comic__state">
          {{ t('comicNoPages' /* i18n: 这本漫画没有可阅读的页面 */) }}
        </div>

        <div v-else-if="mode === 'scroll'" class="comic__pages">
          <div
            v-for="page in book?.pages ?? []"
            :key="page.index"
            :ref="(el) => setPageEl(el, page.index)"
            class="comic__scroll-page"
            :class="`is-${fit}`"
          >
            <img
              v-if="!failed.has(page.index)"
              :src="pageUrl(resourceId, page.fileId)"
              :alt="`${page.index + 1} / ${total}`"
              loading="lazy"
              decoding="async"
              @error="markFailed(page.index)"
            />
            <div v-else class="comic__page-error">
              <span>{{ t('comicPageLoadFailed' /* i18n: 页面加载失败 */) }}</span>
              <n-button size="tiny" @click="retryPage(page.index)">
                {{ t('retry' /* i18n: 重试 */) }}
              </n-button>
            </div>
            <span class="comic__page-no">{{ page.index + 1 }}</span>
          </div>
        </div>

        <div v-else class="comic__stage" :class="`is-${fit}`">
          <template v-for="page in spread" :key="page.index">
            <div v-if="failed.has(page.index)" class="comic__page-error">
              <span>{{ t('comicPageLoadFailed' /* i18n: 页面加载失败 */) }}</span>
              <n-button size="tiny" @click="retryPage(page.index)">
                {{ t('retry' /* i18n: 重试 */) }}
              </n-button>
            </div>
            <img
              v-else
              :src="pageUrl(resourceId, page.fileId)"
              :alt="`${page.index + 1} / ${total}`"
              decoding="async"
              @error="markFailed(page.index)"
            />
          </template>
        </div>

        <button
          v-if="mode !== 'scroll' && total > 1"
          type="button"
          class="comic__arrow comic__arrow--prev"
          :aria-label="
            direction === 'rtl'
              ? t('comicNextPage' /* i18n: 下一页 */)
              : t('previousPage' /* i18n: 上一页 */)
          "
          :disabled="sideDisabled(-1)"
          @click="sideStep(-1)"
        >
          ‹
        </button>
        <button
          v-if="mode !== 'scroll' && total > 1"
          type="button"
          class="comic__arrow comic__arrow--next"
          :aria-label="
            direction === 'rtl'
              ? t('previousPage' /* i18n: 上一页 */)
              : t('comicNextPage' /* i18n: 下一页 */)
          "
          :disabled="sideDisabled(1)"
          @click="sideStep(1)"
        >
          ›
        </button>
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NSelect, NSlider, NSpin } from 'naive-ui'
import { useRoute, useRouter } from 'vue-router'
import { t } from '@/i18n'
import ComicBookmarkPanel from '@/components/ComicBookmarkPanel/index.vue'
import { useComicReader } from '@/hooks/useComicReader'
import { useComicCollectionReader } from '@/hooks/useComicCollectionReader'

const route = useRoute()
const router = useRouter()
const {
  book,
  loading,
  error,
  current,
  mode,
  fit,
  direction,
  thumbsOpen,
  fullscreen,
  restoredFrom,
  failed,
  viewport,
  bookmarkBusy,
  splitHint,
  total,
  modes,
  fitOptions,
  spread,
  resourceId,
  pageUrl,
  go,
  setMode,
  setPageEl,
  onScroll,
  markFailed,
  retryPage,
  restart,
  reload,
  sideDisabled,
  sideStep,
  toggleDirection,
  toggleThumbs,
  dismissResume,
  toggleFullscreen,
  toggleCurrentBookmark,
  removeBookmarkItem,
  saveCurrentNote,
  updateBookmarkNoteItem,
  addChapterItem,
  removeChapterItem,
  autoSplitItem,
  setVolumeCoverItem,
  clearVolumeCoverItem,
} = useComicReader(() => Number(route.params.id))

const collectionId = computed<number | null>(() => {
  const raw = Array.isArray(route.query.collection)
    ? route.query.collection[0]
    : route.query.collection
  if (typeof raw !== 'string' || !/^\d+$/.test(raw)) return null
  const id = Number(raw)
  return id > 0 ? id : null
})
const {
  position: collectionPosition,
  active: inCollection,
  count: collectionCount,
  next: nextComicEntry,
  atLast: collectionAtLast,
  openNext,
  backToCollection,
} = useComicCollectionReader(
  () => collectionId.value,
  () => resourceId.value,
)
const atBookEnd = computed(() => total.value > 0 && current.value >= total.value - 1)
const coverUrl = (fileId: number): string => pageUrl(resourceId.value, fileId)

function back(): void {
  if (collectionId.value !== null && backToCollection()) return
  void router.push('/library/comic')
}
</script>

<style scoped lang="less">
.comic {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: var(--sm-color-bg-page);
}
.comic__bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--sm-space-2);
  padding: var(--sm-space-2) var(--sm-space-3);
  border-bottom: 1px solid var(--sm-color-border);
  background: var(--sm-color-bg-surface);
}
.comic__title {
  max-width: 280px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: var(--sm-font-base);
  color: var(--sm-color-text);
}
.comic__spacer {
  flex: 1;
}
.comic__position {
  min-width: 64px;
  text-align: center;
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
  font-variant-numeric: tabular-nums;
}
.comic__group {
  display: flex;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  overflow: hidden;
}
.comic__seg {
  border: none;
  background: transparent;
  color: var(--sm-color-text-muted);
  padding: 3px var(--sm-space-2);
  font-size: var(--sm-font-sm);
  cursor: pointer;
}
.comic__seg + .comic__seg {
  border-left: 1px solid var(--sm-color-border);
}
.comic__seg.is-active {
  background: var(--sm-color-bg-muted);
  color: var(--sm-color-text);
  font-weight: 600;
}
.comic__fit {
  width: 108px;
}
.comic__slider {
  padding: 0 var(--sm-space-3);
  border-bottom: 1px solid var(--sm-color-border);
  background: var(--sm-color-bg-surface);
}
.comic__resume {
  display: flex;
  align-items: center;
  gap: var(--sm-space-3);
  padding: var(--sm-space-1) var(--sm-space-3);
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
  background: var(--sm-color-bg-muted);
}
.comic__collection {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--sm-space-2);
  padding: var(--sm-space-1) var(--sm-space-3);
  border-bottom: 1px solid var(--sm-color-border);
  background: var(--sm-color-bg-muted);
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}
.comic__collection-progress {
  font-variant-numeric: tabular-nums;
}
.comic__collection-done {
  color: var(--sm-color-accent);
}
.comic__link {
  border: none;
  background: transparent;
  color: var(--sm-color-accent);
  font-size: var(--sm-font-sm);
  cursor: pointer;
  padding: 0;
}
.comic__body {
  display: flex;
  flex: 1;
  min-height: 0;
}
.comic__thumbs {
  flex: 0 0 148px;
  width: 148px;
  overflow-y: auto;
  padding: var(--sm-space-2);
  border-right: 1px solid var(--sm-color-border);
  background: var(--sm-color-bg-surface);
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  align-content: start;
  gap: 6px;
}
.comic__thumb {
  border: 1px solid transparent;
  border-radius: var(--sm-radius-sm);
  background: transparent;
  padding: 2px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
}
.comic__thumb img {
  width: 100%;
  height: 64px;
  object-fit: cover;
  border-radius: var(--sm-radius-sm);
  background: var(--sm-color-bg-muted);
}
.comic__thumb span {
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}
.comic__thumb.is-active {
  border-color: var(--sm-color-primary);
}
.comic__thumb.is-active span {
  color: var(--sm-color-primary);
  font-weight: 600;
}
.comic__viewport {
  position: relative;
  flex: 1;
  min-width: 0;
  overflow: auto;
  background: var(--sm-color-bg-muted);
  scroll-behavior: smooth;
}
.comic__state {
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--sm-space-2);
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-base);
  padding: var(--sm-space-4);
}
.comic__stage {
  min-height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--sm-space-1);
  padding: var(--sm-space-2);
  box-sizing: border-box;
}
.comic__stage img {
  display: block;
  border-radius: var(--sm-radius-sm);
  background: var(--sm-color-bg-surface);
}
.comic__stage.is-contain img {
  max-width: 100%;
  max-height: calc(100vh - 190px);
  object-fit: contain;
}
.comic__stage.is-width {
  align-items: flex-start;
}
.comic__stage.is-width img {
  width: 100%;
  height: auto;
}
.comic__stage.is-height img {
  height: calc(100vh - 190px);
  width: auto;
  max-width: 100%;
  object-fit: contain;
}
.comic__pages {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: var(--sm-space-2);
}
.comic__scroll-page {
  position: relative;
  width: 100%;
  display: flex;
  justify-content: center;
}
.comic__scroll-page img {
  display: block;
}
.comic__scroll-page.is-contain img {
  max-width: 100%;
  height: auto;
}
.comic__scroll-page.is-width img {
  width: 100%;
  height: auto;
}
.comic__scroll-page.is-height img {
  max-height: calc(100vh - 160px);
  width: auto;
  max-width: 100%;
  object-fit: contain;
}
.comic__page-no {
  position: absolute;
  right: var(--sm-space-2);
  top: var(--sm-space-2);
  padding: 0 6px;
  border-radius: 999px;
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
  background: var(--sm-color-bg-surface);
  opacity: 0.8;
}
.comic__page-error {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--sm-space-2);
  min-height: 200px;
  min-width: 200px;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.comic__arrow {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  width: 36px;
  height: 72px;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-surface);
  color: var(--sm-color-text);
  font-size: var(--sm-font-xl);
  cursor: pointer;
  opacity: 0.5;
  z-index: var(--sm-z-sticky);
}
.comic__arrow:hover:not(:disabled) {
  opacity: 0.95;
}
.comic__arrow:disabled {
  opacity: 0;
  pointer-events: none;
}
.comic__arrow--prev {
  left: var(--sm-space-2);
}
.comic__arrow--next {
  right: var(--sm-space-2);
}
@media (max-width: 900px) {
  .comic__title {
    max-width: 160px;
  }
  .comic__fit {
    width: 92px;
  }
  .comic__thumbs {
    flex-basis: 110px;
    width: 110px;
    grid-template-columns: 1fr;
  }
}
</style>
