<template>
  <div class="reader">
    <aside class="reader__toc">
      <div class="reader__book">{{ book?.title || t('novelReader' /* i18n: 阅读 */) }}</div>
      <div v-if="book?.author" class="reader__author">{{ book.author }}</div>
      <div class="reader__chapters">
        <button
          v-for="item in chapters ?? []"
          :key="item.index"
          class="reader__chapter"
          :class="{ 'reader__chapter--active': item.index === current }"
          @click="go(item.index)"
        >
          {{ item.title }}
        </button>
      </div>
    </aside>
    <main class="reader__main">
      <header class="reader__bar">
        <n-button size="small" quaternary @click="back">{{
          t('backToLibrary' /* i18n: 返回资源库 */)
        }}</n-button>
        <span class="reader__position"> {{ current + 1 }} / {{ chapters.length ?? 0 }} </span>
        <div class="reader__actions">
          <n-button size="small" quaternary @click="rulesOpen = !rulesOpen">
            {{ t('parseRules' /* i18n: 解析规则 */) }}
          </n-button>
          <n-button size="small" quaternary @click="openWindow">{{
            t('openInWindow' /* i18n: 独立窗口 */)
          }}</n-button>
          <n-button size="small" :disabled="current <= 0" @click="go(current - 1)">
            {{ t('previousChapter' /* i18n: 上一章 */) }}
          </n-button>
          <n-button
            size="small"
            :disabled="!book || current >= book.chapters.length - 1"
            @click="go(current + 1)"
          >
            {{ t('nextChapter' /* i18n: 下一章 */) }}
          </n-button>
          <n-button size="small" quaternary @click="fontSize = Math.max(14, fontSize - 1)"
            >A-</n-button
          >
          <n-button size="small" quaternary @click="fontSize = Math.min(28, fontSize + 1)"
            >A+</n-button
          >
        </div>
      </header>
      <div v-if="rulesOpen" class="reader__rules">
        <p class="sm-hint">
          {{ t('parseRulesHint' /* i18n: 每行一个正则，匹配章节标题。 */) }}
        </p>
        <n-input
          v-model:value="rulesText"
          type="textarea"
          :autosize="{ minRows: 4, maxRows: 8 }"
          placeholder="^Chapter\\s+[0-9]+.*"
        />
        <div class="reader__rules-actions">
          <span v-if="preview" class="sm-hint">
            {{ t('parseRulePreview' /* i18n: 预览：{count} 章 */, { count: preview.count }) }}
          </span>
          <n-button size="small" @click="previewRule">
            {{ t('preview' /* i18n: 预览 */) }}
          </n-button>
          <n-button size="small" type="primary" @click="applyRules">
            {{ t('apply' /* i18n: 应用 */) }}
          </n-button>
        </div>
        <ol v-if="preview" class="reader__rule-titles">
          <li v-for="title in preview.titles" :key="title">{{ title }}</li>
        </ol>
      </div>
      <div v-if="loading" class="reader__state">
        <n-spin size="small" />
      </div>
      <div v-else-if="error" class="reader__state">{{ error }}</div>
      <article v-else class="reader__body" :style="{ fontSize: `${fontSize}px` }">
        <h2 class="reader__title">{{ chapter?.title }}</h2>
        <p v-for="(paragraph, index) in paragraphs" :key="index" class="reader__paragraph">
          {{ paragraph }}
        </p>
      </article>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { NButton, NInput, NSpin } from 'naive-ui'
import { useRoute, useRouter } from 'vue-router'
import { t } from '@/i18n'
import { useNovel } from '@/hooks/useNovel'
import type { NovelChapter } from '@/hooks/useNovel'

const route = useRoute()
const router = useRouter()
const { book, loading, error, load } = useNovel()
const current = ref(0)
const fontSize = ref(18)
const rulesOpen = ref(false)
const rulesText = ref('')
const customChapters = ref<NovelChapter[] | null>(null)
const preview = ref<{ count: number; titles: string[] } | null>(null)

const chapters = computed(() => customChapters.value ?? book.value?.chapters ?? [])
const chapter = computed(() => chapters.value[current.value] ?? null)
const paragraphs = computed(() =>
  (chapter.value?.content ?? '')
    .split(/\n+/)
    .map((line) => line.trim())
    .filter(Boolean),
)

function go(index: number): void {
  if (!book.value) return
  const next = Math.min(Math.max(index, 0), book.value.chapters.length - 1)
  current.value = next
  window.scrollTo({ top: 0 })
}

function back(): void {
  void router.push('/library/novel')
}

function openWindow(): void {
  const id = Number(route.params.id)
  if (!Number.isFinite(id)) return
  void window.electron?.openReaderWindow?.(id)
}

function parseByRules(): NovelChapter[] {
  const base = book.value?.chapters ?? []
  const patterns = rulesText.value
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
  if (!patterns.length) return []
  let matcher: RegExp
  try {
    matcher = new RegExp(patterns.map((line) => `(?:${line})`).join('|'), 'gm')
  } catch {
    return []
  }
  const text = base.map((item) => item.content).join('\n\n')
  const matches = [...text.matchAll(matcher)]
  return matches.map((match, index) => {
    const start = (match.index ?? 0) + match[0].length
    const end = index + 1 < matches.length ? (matches[index + 1].index ?? text.length) : text.length
    return {
      index,
      title: match[0].trim().slice(0, 120),
      content: text.slice(start, end).trim(),
    }
  })
}

function previewRule(): void {
  const parsed = parseByRules()
  preview.value = { count: parsed.length, titles: parsed.slice(0, 5).map((item) => item.title) }
}

function applyRules(): void {
  const parsed = parseByRules()
  if (!parsed.length) {
    preview.value = { count: 0, titles: [] }
    return
  }
  customChapters.value = parsed
  current.value = 0
  const id = Number(route.params.id)
  if (Number.isFinite(id)) {
    localStorage.setItem(`novel-rules:${id}`, rulesText.value)
  }
  preview.value = { count: parsed.length, titles: parsed.slice(0, 5).map((item) => item.title) }
}

watch(book, (value) => {
  if (!value) return
  const id = Number(route.params.id)
  const stored = Number.isFinite(id) ? localStorage.getItem(`novel-rules:${id}`) : null
  rulesText.value = stored ?? ''
  customChapters.value = null
  current.value = 0
  if (stored?.trim()) applyRules()
})

function onKey(event: KeyboardEvent): void {
  if (event.key === 'ArrowLeft') go(current.value - 1)
  else if (event.key === 'ArrowRight') go(current.value + 1)
}

onMounted(async () => {
  window.addEventListener('keydown', onKey)
  await load(Number(route.params.id))
})

onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>

<style scoped>
.reader {
  display: flex;
  height: 100%;
  min-height: 0;
  background: var(--sm-color-bg-page);
}
.reader__toc {
  display: flex;
  flex-direction: column;
  min-height: 0;
  width: 240px;
  flex: 0 0 240px;
  border-right: 1px solid var(--sm-color-border);
  padding: var(--sm-space-3);
  overflow: hidden;
}
.reader__book {
  color: var(--sm-color-text);
  font-size: var(--sm-font-md);
  font-weight: 600;
  margin-bottom: var(--sm-space-1);
}
.reader__author {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
  margin-bottom: var(--sm-space-3);
}
.reader__chapters {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-height: 0;
  overflow-y: auto;
}
.reader__chapter {
  text-align: left;
  border: none;
  background: transparent;
  color: var(--sm-color-text-muted);
  cursor: pointer;
  padding: 6px 8px;
  border-radius: var(--sm-radius-sm);
  font-size: var(--sm-font-sm);
}
.reader__chapter:hover {
  background: var(--sm-color-bg-muted);
  color: var(--sm-color-text);
}
.reader__chapter--active {
  background: var(--sm-color-bg-muted);
  color: var(--sm-color-primary);
  font-weight: 600;
}
.reader__main {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.reader__bar {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  padding: var(--sm-space-2) var(--sm-space-3);
  border-bottom: 1px solid var(--sm-color-border);
}
.reader__position {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
  margin-left: auto;
}
.reader__actions {
  display: flex;
  gap: var(--sm-space-1);
}
.reader__rules {
  padding: var(--sm-space-3);
  border-bottom: 1px solid var(--sm-color-border);
  background: var(--sm-color-bg-surface);
}

.reader__rules-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--sm-space-2);
  margin-top: var(--sm-space-2);
}

.reader__rule-titles {
  margin: var(--sm-space-2) 0 0;
  padding-left: 20px;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}

.reader__state {
  padding: var(--sm-space-4);
  color: var(--sm-color-text-muted);
}
.reader__body {
  flex: 1 1 auto;
  overflow-y: auto;
  padding: var(--sm-space-4) max(24px, calc((100% - 720px) / 2));
  color: var(--sm-color-text);
  line-height: 1.8;
}
.reader__title {
  font-size: var(--sm-font-xl);
  margin: 0 0 var(--sm-space-4);
}
.reader__paragraph {
  margin: 0 0 var(--sm-space-3);
  text-indent: 2em;
}
</style>
