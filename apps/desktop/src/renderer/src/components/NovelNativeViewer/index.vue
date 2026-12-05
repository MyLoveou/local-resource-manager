<script setup lang="ts">
/** 原版阅读：PDF 用 Chromium 内置 viewer，EPUB 用 epub.js 保真渲染。 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import ePub, { type Book, type Rendition } from 'epubjs'
import { NButton, NInputNumber } from 'naive-ui'
import { t } from '@/i18n'

const props = defineProps<{
  src: string
  format: 'pdf' | 'epub'
  initialLocator?: string | null
}>()

const emit = defineEmits<{
  progress: [payload: { locatorType: 'pdf' | 'epub'; locator: string; percent: number }]
}>()

const page = ref(1)
const pages = ref(0)
const epubHost = ref<HTMLElement | null>(null)
const loading = ref(true)
const failed = ref('')
const tocOpen = ref(false)
const toc = ref<{ label: string; href: string; depth: number }[]>([])
let book: Book | null = null
let rendition: Rendition | null = null
let disposed = false

function flattenToc(items: { label?: string; href?: string; subitems?: unknown[] }[], depth = 0) {
  const out: { label: string; href: string; depth: number }[] = []
  for (const item of items) {
    if (item.href) out.push({ label: item.label || item.href, href: item.href, depth })
    const children = (item.subitems ?? []) as {
      label?: string
      href?: string
      subitems?: unknown[]
    }[]
    if (children.length) out.push(...flattenToc(children, depth + 1))
  }
  return out
}

function openToc(href: string): void {
  void rendition?.display(href)
  tocOpen.value = false
}

const pdfSrc = computed(() => `${props.src}#page=${page.value}&view=FitH&toolbar=1`)

function initialPage(): number {
  const match = /^page:(\d+)$/.exec(props.initialLocator ?? '')
  return match ? Math.max(1, Number(match[1])) : 1
}

function goPage(next: number): void {
  const total = pages.value || Number.MAX_SAFE_INTEGER
  page.value = Math.max(1, Math.min(next, total))
  emit('progress', {
    locatorType: 'pdf',
    locator: `page:${page.value}`,
    percent: pages.value ? (page.value - 1) / pages.value : 0,
  })
}

async function mountEpub(): Promise<void> {
  if (!epubHost.value) return
  loading.value = true
  failed.value = ''
  try {
    book = ePub(props.src)
    await book.ready
    const navigation = await book.loaded.navigation
    toc.value = flattenToc(navigation.toc as never[])
    pages.value = 0
    rendition = book.renderTo(epubHost.value, {
      width: '100%',
      height: '100%',
      flow: 'paginated',
      spread: 'auto',
    })
    await rendition.display(props.initialLocator || undefined)
    await book.locations.generate(1200)
    rendition.on('relocated', (location: { start?: { cfi?: string; percentage?: number } }) => {
      const cfi = location.start?.cfi
      if (!cfi || disposed) return
      const percent =
        location.start?.percentage ??
        (book && book.locations.length() ? book.locations.percentageFromCfi(cfi) : 0)
      emit('progress', { locatorType: 'epub', locator: cfi, percent })
    })
  } catch {
    failed.value = t('novelNativeFailed' /* i18n: 原版渲染失败，可切回文本模式 */)
  } finally {
    loading.value = false
  }
}

function destroyEpub(): void {
  disposed = true
  rendition?.destroy()
  rendition = null
  book?.destroy()
  book = null
}

onMounted(async () => {
  if (props.format === 'pdf') {
    page.value = initialPage()
    loading.value = false
    window.addEventListener('message', onPdfMessage)
    return
  }
  await nextTick()
  await mountEpub()
})

function onPdfMessage(event: MessageEvent): void {
  const data = event.data as { type?: string; page?: number; pages?: number } | null
  if (data?.type !== 'pdf-pages') return
  if (typeof data.pages === 'number') pages.value = data.pages
}

onBeforeUnmount(() => {
  window.removeEventListener('message', onPdfMessage)
  destroyEpub()
})

watch(
  () => props.initialLocator,
  (value) => {
    if (props.format !== 'epub' || !rendition || !value) return
    rendition.display(value)
  },
)
</script>

<template>
  <div class="native-viewer">
    <div v-if="format === 'pdf'" class="native-viewer__pdf">
      <div class="native-viewer__bar">
        <n-button size="tiny" secondary :disabled="page <= 1" @click="goPage(page - 1)">
          {{ t('prevPage' /* i18n: 上一页 */) }}
        </n-button>
        <n-input-number v-model:value="page" size="tiny" :min="1" :max="pages || 9999" />
        <span class="native-viewer__total">/ {{ pages || '—' }}</span>
        <n-button size="tiny" secondary @click="goPage(page + 1)">
          {{ t('nextPage' /* i18n: 下一页 */) }}
        </n-button>
      </div>
      <iframe :src="pdfSrc" class="native-viewer__frame" title="PDF" />
    </div>
    <div v-else class="native-viewer__epub-wrap">
      <div class="native-viewer__bar">
        <n-button size="tiny" secondary :disabled="!toc.length" @click="tocOpen = !tocOpen">
          {{ t('toc' /* i18n: 目录 */) }}
        </n-button>
      </div>
      <div class="native-viewer__epub-body">
        <aside v-if="tocOpen" class="native-viewer__toc">
          <button
            v-for="item in toc"
            :key="item.href"
            type="button"
            class="native-viewer__toc-item"
            :style="{ paddingLeft: `${8 + item.depth * 12}px` }"
            @click="openToc(item.href)"
          >
            {{ item.label }}
          </button>
        </aside>
        <div ref="epubHost" class="native-viewer__epub" />
      </div>
      <div v-if="loading" class="native-viewer__tip">
        {{ t('novelLoading' /* i18n: 加载中… */) }}
      </div>
      <div v-if="failed" class="native-viewer__tip">{{ failed }}</div>
    </div>
  </div>
</template>

<style scoped>
.native-viewer {
  display: flex;
  flex: 1;
  min-height: 0;
  flex-direction: column;
}
.native-viewer__pdf,
.native-viewer__epub-wrap {
  display: flex;
  flex: 1;
  min-height: 0;
  flex-direction: column;
}
.native-viewer__bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  border-bottom: 1px solid var(--sm-color-border);
}
.native-viewer__total {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.native-viewer__frame {
  flex: 1;
  min-height: 0;
  width: 100%;
  border: 0;
  background: var(--sm-color-bg-surface);
}
.native-viewer__epub-body {
  display: flex;
  flex: 1;
  min-height: 0;
}
.native-viewer__toc {
  width: 220px;
  flex: none;
  overflow-y: auto;
  padding: 6px 0;
  border-right: 1px solid var(--sm-color-border);
  background: var(--sm-color-bg-surface);
}
.native-viewer__toc-item {
  display: block;
  width: 100%;
  padding: 4px 8px;
  border: 0;
  background: none;
  color: var(--sm-color-text);
  font-size: var(--sm-font-sm);
  text-align: left;
  cursor: pointer;
}
.native-viewer__toc-item:hover {
  background: var(--sm-color-bg-muted);
}
.native-viewer__epub {
  flex: 1;
  min-height: 0;
  background: var(--sm-color-bg-surface);
}
.native-viewer__tip {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--sm-color-text-muted);
}
</style>
