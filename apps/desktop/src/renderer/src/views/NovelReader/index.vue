<template>
  <div class="reader" :class="[`reader--${themeName}`, { 'reader--page': mode === 'page' }]">
    <aside class="reader__toc">
      <div class="reader__book">{{ book?.title || t('novelReader' /* i18n: 阅读 */) }}</div>
      <div v-if="book?.author" class="reader__author">{{ book.author }}</div>
      <div v-if="viewMode === 'text'" class="reader__chapters">
        <button
          v-for="item in chapters"
          :key="item.index"
          :ref="(el) => setChapterRef(item.index, el)"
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
        <n-button v-if="!readerOnly" size="small" quaternary @click="back">{{
          t('backToLibrary' /* i18n: 返回资源库 */)
        }}</n-button>
        <span v-if="viewMode === 'text'" class="reader__position">
          {{ current + 1 }} / {{ chapters.length }}
        </span>
        <div class="reader__actions">
          <n-button v-if="nativeAvailable" size="small" quaternary @click="toggleView">
            {{
              viewMode === 'native'
                ? t('textMode' /* i18n: 文本模式 */)
                : t('nativeMode' /* i18n: 原版模式 */)
            }}
          </n-button>
          <n-button size="small" quaternary @click="cleanRulesOpen = true">
            {{ t('novelRules' /* i18n: 清理规则 */) }}
          </n-button>
          <n-button
            v-if="viewMode === 'native' && book?.format === 'pdf'"
            size="small"
            quaternary
            @click="pdfNotesOpen = !pdfNotesOpen"
          >
            {{ t('pdfAnnotations' /* i18n: PDF 批注 */) }}
          </n-button>
          <n-button size="small" quaternary @click="toggleMode">
            {{
              mode === 'scroll'
                ? t('scrollMode' /* i18n: 滚动模式 */)
                : t('pageMode' /* i18n: 翻页模式 */)
            }}
          </n-button>
          <n-button size="small" quaternary @click="searchOpen = !searchOpen">
            {{ t('searchInBook' /* i18n: 搜索全书 */) }}
          </n-button>
          <n-button size="small" quaternary @click="settingsOpen = !settingsOpen">
            {{ t('readerSettings' /* i18n: 阅读样式 */) }}
          </n-button>
          <n-button size="small" quaternary @click="rulesOpen = !rulesOpen">
            {{ t('parseRules' /* i18n: 解析规则 */) }}
          </n-button>
          <n-button size="small" quaternary :disabled="!selection" @click="annotationOpen = true">
            {{ t('addAnnotation' /* i18n: 添加批注 */) }}
          </n-button>
          <n-button size="small" quaternary @click="annotationsOpen = true">
            {{ t('annotations' /* i18n: 批注 */) }}
          </n-button>
          <n-button size="small" quaternary @click="openOcrEngine">
            {{ t('ocrEngine' /* i18n: OCR 引擎 */) }}
          </n-button>
          <n-button size="small" quaternary @click="openOcrExtract">
            {{ t('extractText' /* i18n: 提取文本 */) }}
          </n-button>
          <n-button v-if="!readerOnly" size="small" quaternary @click="openWindow">{{
            t('openInWindow' /* i18n: 独立窗口 */)
          }}</n-button>
          <n-button size="small" :disabled="current <= 0" @click="go(current - 1)">
            {{ t('previousChapter' /* i18n: 上一章 */) }}
          </n-button>
          <n-button
            size="small"
            :disabled="current >= chapters.length - 1"
            @click="go(current + 1)"
          >
            {{ t('nextChapter' /* i18n: 下一章 */) }}
          </n-button>
        </div>
      </header>

      <div v-if="ocrState && ocrState.state !== 'done'" class="reader__ocr">
        <template v-if="ocrPending">
          <span>{{ t('ocrScanning' /* i18n: 扫描版 PDF 正在后台识别文字 */) }}</span>
          <span class="sm-hint">
            {{ ocrState.done }} / {{ ocrState.total || ocrState.totalPages }}
            <template v-if="ocrState.percent"> · {{ Math.round(ocrState.percent) }}%</template>
          </span>
          <span class="sm-hint">{{
            t('ocrReadingHint' /* i18n: 可先切到原版模式阅读，识别完成后文本模式自动可用 */)
          }}</span>
        </template>
        <template v-else-if="ocrState.retryable">
          <span>{{ ocrState.error || t('ocrFailed' /* i18n: 文字识别未完成 */) }}</span>
          <n-button size="tiny" @click="retryOcr">{{
            t('ocrRetry' /* i18n: 重试识别 */)
          }}</n-button>
        </template>
      </div>

      <section v-if="settingsOpen" class="reader__panel">
        <NovelReaderSettings
          v-model:font-size="fontSize"
          v-model:line-height="lineHeight"
          v-model:font-family="fontFamily"
          v-model:theme-name="themeName"
          v-model:width="width"
        />
      </section>

      <section
        v-if="pdfNotesOpen && viewMode === 'native' && book?.format === 'pdf'"
        class="reader__panel"
      >
        <NovelPdfAnnotations
          :resource-id="book.resourceId"
          :page="nativePage"
          :open="pdfNotesOpen"
        />
      </section>

      <section v-if="searchOpen" class="reader__panel">
        <NovelReaderSearch
          v-model:query="query"
          v-model:replace-from="replaceFrom"
          v-model:replace-to="replaceTo"
          :results="results"
          :searched="searched"
          :saving="saving"
          :can-reset="!customChapters"
          @search="runSearch"
          @replace="replaceCurrent"
          @edit="openEditor"
          @reset="resetCurrent"
          @jump="jumpTo"
        />
      </section>

      <div v-if="rulesOpen" class="reader__panel">
        <NovelParseRules
          v-model:rules-text="rulesText"
          :preview="preview"
          @preview="previewRule"
          @apply="applyRules"
        />
      </div>

      <div v-if="loading" class="reader__state">
        <n-spin size="small" />
      </div>
      <div v-else-if="error" class="reader__state">{{ error }}</div>
      <template v-else>
        <NovelNativeViewer
          v-if="viewMode === 'native' && book?.contentUrl"
          :src="book.contentUrl"
          :format="book.format === 'pdf' ? 'pdf' : 'epub'"
          :initial-locator="initialLocator"
          @progress="handleNativeProgress"
        />
        <template v-else>
          <p v-if="!chapters.length && !loading" class="reader__state sm-hint">
            {{ t('ocrReadingHint' /* i18n: 可先切到原版模式阅读，识别完成后文本模式自动可用 */) }}
          </p>
          <article
            ref="bodyRef"
            class="reader__body"
            :class="`reader__body--${width}`"
            :style="bodyStyle"
            @scroll="onBodyScroll"
            @mouseup="onSelectText"
          >
            <section v-for="item in scrollChapters" :key="item.index" class="reader__chapter-block">
              <h2 class="reader__title">{{ item.title }}</h2>
              <p
                v-for="(paragraph, index) in paragraphsOf(item.index)"
                :key="index"
                class="reader__paragraph"
                :data-chapter="item.index"
                :data-paragraph="index"
              >
                {{ paragraph }}
              </p>
            </section>
          </article>
          <div v-if="mode === 'page'" class="reader__pager">
            <n-button size="small" @click="pageBy(-1)">{{
              t('pageUp' /* i18n: 上一页 */)
            }}</n-button>
            <n-button size="small" @click="pageBy(1)">{{
              t('pageDown' /* i18n: 下一页 */)
            }}</n-button>
          </div>
        </template>
      </template>
    </main>

    <n-modal
      v-model:show="editorOpen"
      class="sm-dialog--lg"
      preset="card"
      :title="t('editChapter' /* i18n: 编辑本章 */)"
    >
      <n-input
        v-model:value="editorText"
        type="textarea"
        :autosize="{ minRows: 16, maxRows: 28 }"
      />
      <template #footer>
        <div class="reader__pager">
          <span class="sm-hint">{{ t('localOnlyHint' /* i18n: 编辑与替换仅本次阅读生效 */) }}</span>
          <n-button size="small" @click="editorOpen = false">{{
            t('cancel' /* i18n: 取消 */)
          }}</n-button>
          <n-button size="small" type="primary" @click="saveEditor">
            {{ t('save' /* i18n: 保存 */) }}
          </n-button>
        </div>
      </template>
    </n-modal>

    <n-modal
      v-model:show="annotationOpen"
      class="sm-dialog--sm"
      preset="card"
      :title="t('addAnnotation' /* i18n: 添加批注 */)"
    >
      <p v-if="selection" class="sm-hint">
        {{ t('annotationQuote' /* i18n: 「{text}」 */, { text: selection.text }) }}
      </p>
      <n-input
        v-model:value="annotationNote"
        type="textarea"
        :rows="3"
        :placeholder="t('annotationNote' /* i18n: 批注备注 */)"
      />
      <template #footer>
        <div class="reader__pager">
          <n-button size="small" @click="annotationOpen = false">{{
            t('cancel' /* i18n: 取消 */)
          }}</n-button>
          <n-button size="small" type="primary" :loading="annotationBusy" @click="saveAnnotation">
            {{ t('save' /* i18n: 保存 */) }}
          </n-button>
        </div>
      </template>
    </n-modal>

    <n-modal
      v-model:show="annotationsOpen"
      class="sm-dialog--md"
      preset="card"
      :title="t('annotations' /* i18n: 批注 */)"
    >
      <p v-if="!annotations.length" class="sm-hint">
        {{ t('annotationsEmpty' /* i18n: 还没有批注 */) }}
      </p>
      <ul v-else class="reader__annotation-list">
        <li v-for="item in annotations" :key="item.id">
          <strong>{{
            t('chapterNumber' /* i18n: 第 {count} 章 */, { count: item.chapterIndex + 1 })
          }}</strong>
          <span>{{ item.text }}</span>
          <small v-if="item.note">{{ item.note }}</small>
          <n-button size="tiny" quaternary @click="removeAnnotation(item.id)">{{
            t('delete' /* i18n: 删除 */)
          }}</n-button>
        </li>
      </ul>
    </n-modal>

    <n-modal
      v-model:show="ocrOpen"
      class="sm-dialog--sm"
      preset="card"
      :title="t('ocrEngine' /* i18n: OCR 引擎 */)"
    >
      <p v-if="ocrLoading" class="sm-hint">{{ t('loading' /* i18n: 加载中… */) }}</p>
      <template v-else-if="ocr">
        <p>
          {{
            ocr.installed
              ? t('ocrBuiltinReady' /* i18n: 内置 RapidOCR 可用（随应用提供，无需安装） */)
              : t(
                  'ocrBuiltinMissing' /* i18n: 内置 RapidOCR 不可用，请重新安装应用或检查后端依赖 */,
                )
          }}
        </p>
        <p v-if="ocr.version" class="sm-hint">{{ ocr.version }}</p>
        <p v-if="ocr.languages.length" class="sm-hint">{{ ocr.languages.join(', ') }}</p>
        <n-button size="small" @click="loadOcr">{{ t('refresh' /* i18n: 刷新 */) }}</n-button>
      </template>
    </n-modal>

    <n-modal
      v-model:show="ocrExtractOpen"
      class="sm-dialog--lg"
      preset="card"
      :title="t('extractText' /* i18n: 提取文本 */)"
    >
      <p class="sm-hint">
        {{
          t(
            'ocrExtractHint' /* i18n: 仅扫描版 PDF/图片需要；使用内置 RapidOCR，无需安装额外引擎或语言包 */,
          )
        }}
      </p>
      <p class="sm-hint">
        {{ t('ocrLanguageHint' /* i18n: 识别语言（内置模型支持 chi_sim / eng） */) }}
      </p>
      <div class="reader__ocr-row">
        <n-select v-model:value="ocrLanguage" :options="ocrLanguageOptions" style="width: 160px" />
        <n-button size="small" type="primary" :loading="ocrExtracting" @click="extractOcrText">
          {{ t('ocrStart' /* i18n: 开始提取 */) }}
        </n-button>
      </div>
      <p v-if="ocrProgress && ocrWaiting" class="sm-hint">
        {{ t('ocrProgress' /* i18n: 已处理页 */) }} {{ ocrProgress.done }} /
        {{ ocrProgress.total || '…' }} · {{ Math.round(ocrProgress.percent) }}%
      </p>
      <p v-if="ocrError" class="sm-hint">{{ ocrError }}</p>
      <template v-if="ocrResult">
        <p class="sm-hint">
          {{ t('ocrPagesDone' /* i18n: 已识别页数 */) }} {{ ocrResult.pages.length }} /
          {{ ocrResult.totalPages }}
          <span v-if="ocrResult.truncated">({{ t('ocrTruncated' /* i18n: 已截断 */) }})</span>
        </p>
        <n-input :value="ocrResult.text" type="textarea" :rows="14" readonly />
      </template>
    </n-modal>

    <NovelRulesDrawer
      v-if="book?.resourceId != null"
      v-model:show="cleanRulesOpen"
      :resource-id="book.resourceId"
      @applied="reloadBook"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NInput, NModal, NSelect, NSpin } from 'naive-ui'
import { t } from '@/i18n'
import NovelNativeViewer from '@/components/NovelNativeViewer/index.vue'
import NovelParseRules from '@/components/NovelParseRules/index.vue'
import NovelPdfAnnotations from '@/components/NovelPdfAnnotations/index.vue'
import NovelReaderSearch from '@/components/NovelReaderSearch/index.vue'
import NovelReaderSettings from '@/components/NovelReaderSettings/index.vue'
import NovelRulesDrawer from '@/components/NovelRulesDrawer/index.vue'
import { useNovelReader } from '@/hooks/useNovelReader'
import { useNovelAnnotations } from '@/hooks/useNovelAnnotations'

const route = useRoute()
const router = useRouter()
const resourceId = computed(() => Number(route.params.id))
const readerOnly = computed(() => route.path.startsWith('/read/') && route.query.reader === '1')

const {
  book,
  loading,
  error,
  saving,
  current,
  chapters,
  customChapters,
  scrollChapters,
  paragraphsOf,
  onBodyScroll,
  bodyStyle,
  bodyRef,
  rulesOpen,
  rulesText,
  preview,
  settingsOpen,
  fontSize,
  lineHeight,
  fontFamily,
  themeName,
  width,
  searchOpen,
  query,
  searched,
  results,
  replaceFrom,
  replaceTo,
  editorOpen,
  editorText,
  mode,
  viewMode,
  initialLocator,
  cleanRulesOpen,
  ocrState,
  ocrPending,
  retryOcr,
  nativeAvailable,
  setChapterRef,
  go,
  toggleMode,
  pageBy,
  toggleView,
  onNativeProgress,
  openWindow,
  runSearch,
  jumpTo,
  replaceCurrent,
  resetCurrent,
  openEditor,
  saveEditor,
  previewRule,
  applyRules,
  reloadBook,
} = useNovelReader(
  () => resourceId.value,
  () => readerOnly.value,
)

const {
  annotationOpen,
  annotationsOpen,
  annotations,
  annotationNote,
  annotationBusy,
  selection,
  ocrOpen,
  ocrLoading,
  ocr,
  ocrExtractOpen,
  ocrExtracting,
  ocrLanguage,
  ocrResult,
  ocrError,
  ocrProgress,
  ocrWaiting,
  onSelectText,
  loadAnnotations,
  saveAnnotation,
  removeAnnotation,
  loadOcr,
  openOcrEngine,
  openOcrExtract,
  extractOcrText,
} = useNovelAnnotations(() => resourceId.value)

const ocrLanguageOptions = [
  { label: 'chi_sim', value: 'chi_sim' },
  { label: 'eng', value: 'eng' },
]

onMounted(() => {
  void loadAnnotations()
})

function back(): void {
  void router.push('/library/novel')
}

const nativePage = ref(1)
const pdfNotesOpen = ref(false)

function handleNativeProgress(payload: {
  locatorType: 'pdf' | 'epub'
  locator: string
  percent: number
}): void {
  const match = /^page:(\d+)$/.exec(payload.locator)
  if (match) nativePage.value = Math.max(1, Number(match[1]))
  onNativeProgress(payload)
}
</script>

<style scoped>
.reader__ocr-row {
  display: flex;
  gap: var(--sm-space-2);
  align-items: center;
  margin: var(--sm-space-2) 0;
}
.reader {
  display: flex;
  height: 100%;
  min-height: 0;
  background: var(--sm-color-bg-page);
  color: var(--sm-color-text);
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
.reader__ocr {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sm-space-2);
  padding: var(--sm-space-1) var(--sm-space-3);
  border-bottom: 1px solid var(--sm-color-border);
  background: var(--sm-color-bg-muted);
  font-size: var(--sm-font-sm);
}
.reader__position {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
  margin-left: auto;
}
.reader__actions {
  display: flex;
  gap: var(--sm-space-1);
  flex-wrap: wrap;
}
.reader__panel {
  padding: var(--sm-space-3);
  border-bottom: 1px solid var(--sm-color-border);
  background: var(--sm-color-bg-surface);
}
.reader__state {
  padding: var(--sm-space-4);
  color: var(--sm-color-text-muted);
}
.reader__body {
  flex: 1 1 auto;
  overflow-y: auto;
  padding: var(--sm-space-4) max(24px, calc((100% - 720px) / 2));
  line-height: 1.8;
}
.reader__body--narrow {
  padding-left: max(24px, calc((100% - 560px) / 2));
  padding-right: max(24px, calc((100% - 560px) / 2));
}
.reader__body--wide {
  padding-left: max(24px, calc((100% - 960px) / 2));
  padding-right: max(24px, calc((100% - 960px) / 2));
}
.reader__title {
  font-size: var(--sm-font-xl);
  margin: 0 0 var(--sm-space-4);
}
.reader__paragraph {
  margin: 0 0 var(--sm-space-3);
  text-indent: 2em;
}
.reader__pager {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--sm-space-2);
  padding: var(--sm-space-2) var(--sm-space-3);
  border-top: 1px solid var(--sm-color-border);
}
.reader--sepia {
  background: var(--sm-reader-sepia-bg);
  color: var(--sm-reader-sepia-text);
}
.reader--sepia .reader__toc,
.reader--sepia .reader__bar,
.reader--sepia .reader__pager {
  border-color: var(--sm-reader-sepia-border);
}
.reader--sepia .reader__panel {
  background: var(--sm-reader-sepia-panel);
}
.reader--dark {
  background: var(--sm-reader-dark-bg);
  color: var(--sm-reader-dark-text);
}
.reader--dark .reader__toc,
.reader--dark .reader__bar,
.reader--dark .reader__pager {
  border-color: var(--sm-reader-dark-border);
}
.reader--dark .reader__panel {
  background: var(--sm-reader-dark-panel);
}
.reader__annotation-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.reader__annotation-list li {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 6px 8px;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
}
.reader__annotation-list small {
  color: var(--sm-color-text-muted);
}
</style>
