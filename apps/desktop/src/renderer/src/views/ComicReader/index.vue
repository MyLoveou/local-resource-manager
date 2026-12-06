<template>
  <div class="comic">
    <header class="comic__bar">
      <n-button size="small" quaternary @click="back">
        ‹ {{ t('backToLibrary' /* i18n: 返回资源库 */) }}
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
      <n-button size="small" quaternary @click="thumbsOpen = !thumbsOpen">
        {{ t('thumbnails' /* i18n: 页面缩略图 */) }}
      </n-button>
      <ComicBookmarkPanel
        :bookmarks="book?.bookmarks ?? []"
        :current-page="current"
        :busy="bookmarkBusy"
        @toggle="toggleCurrentBookmark"
        @remove="removeBookmarkItem"
        @select="go"
      />
      <n-button size="small" quaternary @click="toggleFullscreen">
        {{
          fullscreen ? t('exitFullscreen' /* i18n: 退出全屏 */) : t('fullscreen' /* i18n: 全屏 */)
        }}
      </n-button>
    </header>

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
      <button type="button" class="comic__link" @click="restoredFrom = 0">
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
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { NButton, NSelect, NSlider, NSpin } from 'naive-ui'
import { useRoute, useRouter } from 'vue-router'
import { t } from '@/i18n'
import ComicBookmarkPanel from '@/components/ComicBookmarkPanel/index.vue'
import { useComic } from '@/hooks/useComic'
import type { ComicPage } from '@/hooks/useComic'
import { notify } from '@/application/notify'

type Mode = 'single' | 'double' | 'scroll'
type Fit = 'contain' | 'width' | 'height'
type Direction = 'rtl' | 'ltr'

const route = useRoute()
const router = useRouter()
const { book, loading, error, load, save, flush, reset, pageUrl, addBookmark, removeBookmark } =
  useComic()

const resourceId = computed(() => Number(route.params.id))
const current = ref(0)
const mode = ref<Mode>(readMode())
const fit = ref<Fit>(readFit())
const direction = ref<Direction>(readDirection())
const thumbsOpen = ref(false)
const fullscreen = ref(false)
const restoredFrom = ref(0)
const bookmarkBusy = ref(false)
const failed = ref(new Set<number>())
const viewport = ref<HTMLElement | null>(null)
const pageEls: (HTMLElement | null)[] = []
let ready = false
let syncing = false
let scrollDriven = false
let scrollRaf = 0

const modes = computed<{ value: Mode; label: string }[]>(() => [
  { value: 'single', label: t('singlePage' /* i18n: 单页 */) },
  { value: 'double', label: t('doublePage' /* i18n: 双页 */) },
  { value: 'scroll', label: t('continuousScroll' /* i18n: 连续滚动 */) },
])
const fitOptions = computed(() => [
  { label: t('fitPage' /* i18n: 适应页面 */), value: 'contain' },
  { label: t('fitWidth' /* i18n: 适应宽度 */), value: 'width' },
  { label: t('fitHeight' /* i18n: 适应高度 */), value: 'height' },
])
const total = computed(() => book.value?.pages.length ?? 0)
const spread = computed<ComicPage[]>(() => {
  const pages = book.value?.pages ?? []
  if (mode.value !== 'double') return pages[current.value] ? [pages[current.value]] : []
  const list = [pages[current.value], pages[current.value + 1]].filter(
    (page): page is ComicPage => page != null,
  )
  return direction.value === 'rtl' ? list.reverse() : list
})

function readMode(): Mode {
  const value = localStorage.getItem('comic:mode')
  return value === 'double' || value === 'scroll' ? value : 'single'
}
function readFit(): Fit {
  const value = localStorage.getItem('comic:fit')
  return value === 'width' || value === 'height' ? value : 'contain'
}
function readDirection(): Direction {
  return localStorage.getItem('comic:direction') === 'ltr' ? 'ltr' : 'rtl'
}

function back(): void {
  void router.push('/library/comic')
}
function goTo(index: number): void {
  const next = Math.min(Math.max(index, 0), Math.max(total.value - 1, 0))
  current.value = next
}
function step(delta: number): void {
  const size = mode.value === 'double' ? 2 : 1
  goTo(current.value + delta * size)
}
function sideOffset(side: -1 | 1): number {
  return direction.value === 'rtl' ? -side : side
}
function sideStep(side: -1 | 1): void {
  step(sideOffset(side))
}
function sideDisabled(side: -1 | 1): boolean {
  const size = mode.value === 'double' ? 2 : 1
  const next = current.value + sideOffset(side) * size
  return next < 0 || next > Math.max(total.value - 1, 0)
}
function go(index: number): void {
  goTo(index)
}
async function toggleCurrentBookmark(): Promise<void> {
  if (bookmarkBusy.value || resourceId.value <= 0) return
  bookmarkBusy.value = true
  try {
    const existing = book.value?.bookmarks.find((item) => item.page === current.value)
    if (existing) {
      await removeBookmark(resourceId.value, existing.id)
    } else {
      await addBookmark(resourceId.value, current.value)
    }
  } catch {
    notify.toast.error(t('operationFailed' /* i18n: 操作失败 */))
  } finally {
    bookmarkBusy.value = false
  }
}
async function removeBookmarkItem(bookmarkId: number): Promise<void> {
  if (bookmarkBusy.value || resourceId.value <= 0) return
  bookmarkBusy.value = true
  try {
    await removeBookmark(resourceId.value, bookmarkId)
  } catch {
    notify.toast.error(t('operationFailed' /* i18n: 操作失败 */))
  } finally {
    bookmarkBusy.value = false
  }
}
function setMode(value: Mode): void {
  mode.value = value
  localStorage.setItem('comic:mode', value)
  if (value === 'scroll') void nextTick(() => scrollToPage(current.value, false))
}
function toggleDirection(): void {
  direction.value = direction.value === 'rtl' ? 'ltr' : 'rtl'
  localStorage.setItem('comic:direction', direction.value)
}
function setPageEl(el: unknown, index: number): void {
  pageEls[index] = (el as HTMLElement | null) ?? null
}
function scrollToPage(index: number, smooth: boolean): void {
  const el = pageEls[index]
  if (!el) return
  syncing = true
  el.scrollIntoView({ block: 'start', behavior: smooth ? 'smooth' : 'auto' })
  window.setTimeout(
    () => {
      syncing = false
    },
    smooth ? 450 : 60,
  )
}
function onScroll(): void {
  if (mode.value !== 'scroll' || syncing || !viewport.value) return
  if (scrollRaf) return
  scrollRaf = requestAnimationFrame(() => {
    scrollRaf = 0
    const host = viewport.value
    if (!host) return
    const line = host.getBoundingClientRect().top + host.clientHeight * 0.35
    let found = 0
    pageEls.forEach((el, index) => {
      if (el && el.getBoundingClientRect().top <= line) found = index
    })
    if (found !== current.value) {
      scrollDriven = true
      current.value = found
    }
  })
}
function markFailed(index: number): void {
  failed.value = new Set(failed.value).add(index)
}
function retryPage(index: number): void {
  const next = new Set(failed.value)
  next.delete(index)
  failed.value = next
}
async function restart(): Promise<void> {
  restoredFrom.value = 0
  goTo(0)
  if (Number.isFinite(resourceId.value)) await reset(resourceId.value).catch(() => undefined)
}
function reload(): void {
  void open(resourceId.value)
}
function preload(index: number): void {
  const pages = book.value?.pages ?? []
  for (const offset of [1, 2, -1]) {
    const page = pages[index + offset]
    if (!page) continue
    const image = new Image()
    image.src = pageUrl(resourceId.value, page.fileId)
  }
}
async function toggleFullscreen(): Promise<void> {
  try {
    if (document.fullscreenElement) await document.exitFullscreen()
    else await document.documentElement.requestFullscreen()
  } catch {
    // 浏览器/窗口不允许全屏时保持当前布局。
  }
}
function onFullscreenChange(): void {
  fullscreen.value = Boolean(document.fullscreenElement)
}
function onKey(event: KeyboardEvent): void {
  const target = event.target as HTMLElement | null
  if (
    target &&
    (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName))
  )
    return
  if (event.key === 'ArrowLeft') sideStep(-1)
  else if (event.key === 'ArrowRight') sideStep(1)
  else if (event.key === 'PageDown' || event.key === ' ') {
    event.preventDefault()
    step(1)
  } else if (event.key === 'PageUp') step(-1)
  else if (event.key === 'Home') goTo(0)
  else if (event.key === 'End') goTo(total.value - 1)
  else if (event.key.toLowerCase() === 'f') void toggleFullscreen()
}
function onVisibility(): void {
  if (document.visibilityState === 'hidden') void flush()
}

watch(current, (page) => {
  if (!ready) return
  if (Number.isFinite(resourceId.value)) save(resourceId.value, page)
  preload(page)
  if (scrollDriven) {
    scrollDriven = false
    return
  }
  if (mode.value === 'scroll' && !syncing) void nextTick(() => scrollToPage(page, true))
})
watch(mode, () => preload(current.value))

async function open(id: number): Promise<void> {
  ready = false
  failed.value = new Set()
  pageEls.length = 0
  current.value = 0
  restoredFrom.value = 0
  if (!Number.isFinite(id)) {
    error.value = t('resourceNotFound' /* i18n: 资源不存在 */)
    loading.value = false
    return
  }
  await load(id)
  if (!book.value) return
  current.value = Math.min(book.value.progress.currentPage, Math.max(total.value - 1, 0))
  restoredFrom.value = current.value > 0 ? current.value + 1 : 0
  ready = true
  preload(current.value)
  if (mode.value === 'scroll') void nextTick(() => scrollToPage(current.value, false))
}

watch(resourceId, (id) => void open(id))

onMounted(async () => {
  window.addEventListener('keydown', onKey)
  window.addEventListener('resize', onScroll)
  document.addEventListener('fullscreenchange', onFullscreenChange)
  document.addEventListener('visibilitychange', onVisibility)
  await open(resourceId.value)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  window.removeEventListener('resize', onScroll)
  document.removeEventListener('fullscreenchange', onFullscreenChange)
  document.removeEventListener('visibilitychange', onVisibility)
  if (scrollRaf) cancelAnimationFrame(scrollRaf)
  void flush()
})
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
