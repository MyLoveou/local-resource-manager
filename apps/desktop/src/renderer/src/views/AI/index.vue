<template>
  <div class="ai-center">
    <header class="ai-center__head">
      <div>
        <h2>{{ t('aiCenter' /* i18n: AI 中心 */) }}</h2>
        <p>
          {{
            t(
              'localChineseImageSearchModelsAnd' /* i18n: 本地中文搜图、模型与索引任务；图片不会上传。 */,
            )
          }}
        </p>
      </div>
      <n-tag :type="statusTagType" size="small" :bordered="false">
        {{ statusLabel }}
      </n-tag>
    </header>

    <n-button-group class="ai-center__tabs" size="small">
      <n-button
        v-for="tab in tabs"
        :key="tab.value"
        :type="activeTab === tab.value ? 'primary' : 'default'"
        @click="activeTab = tab.value"
      >
        {{ tab.label }}
      </n-button>
    </n-button-group>

    <p v-if="ai.error" class="ai-center__error">
      {{ ai.error }}
    </p>

    <template v-if="activeTab === 'search'">
      <section v-if="!ai.modelInstalled" class="ai-setup">
        <h3>{{ t('installChineseClipModel' /* i18n: 安装中文 CLIP 模型 */) }}</h3>
        <p>
          {{
            t(
              'installClipForVisualSearch' /* i18n: 安装约 195 MB 的本地模型后，可按画面内容搜索。OCR 和标题可直接搜索。 */,
            )
          }}
        </p>
        <div class="ai-setup__actions">
          <n-button
            type="primary"
            :loading="installJobActive"
            :disabled="ai.jobActive"
            @click="install"
          >
            {{ t('installModel' /* i18n: 安装模型 */) }}
          </n-button>
          <span v-if="installJobActive" class="ai-muted">
            {{ jobProgressText }}
          </span>
        </div>
        <TaskProgress
          v-if="installJobActive"
          type="line"
          :percentage="jobPercent"
          processing
          :height="6"
        />
      </section>

      <section v-else-if="!ai.canSearch" class="ai-setup">
        <h3>{{ t('buildImageIndex' /* i18n: 建立图片索引 */) }}</h3>
        <p>
          {{ t('thisLibraryHas' /* i18n: 当前图库有 */) }}
          {{
            t('hardcodedALibraryIndexSummary' /* i18n: {total} 张图片，已索引 {indexed} 张。 */, {
              total: ai.total,
              indexed: ai.indexed,
            })
          }}
          {{ t('hardcodedAFirstIndexLocalOnly' /* i18n: 首次索引只在本机计算向量。 */) }}
        </p>
        <div class="ai-setup__actions">
          <n-button
            type="primary"
            :loading="indexJobActive"
            :disabled="ai.jobActive"
            @click="buildIndex(false)"
          >
            {{ t('incrementalIndex' /* i18n: 增量索引 */) }}
          </n-button>
          <n-button size="small" :disabled="ai.jobActive" @click="rebuildIndex">
            {{ t('rebuildAll' /* i18n: 重建全部 */) }}
          </n-button>
          <span v-if="indexJobActive" class="ai-muted">
            {{ jobProgressText }}
          </span>
        </div>
        <TaskProgress
          v-if="indexJobActive"
          type="line"
          :percentage="jobPercent"
          processing
          :height="6"
        />
      </section>

      <div class="ai-searchbar">
        <n-input
          v-model:value="query"
          size="small"
          clearable
          :placeholder="t('searchImagesByText' /* i18n: 搜索图片文字、标题、标签或画面描述 */)"
          @keydown.enter.prevent="runSearch"
        />
        <n-button type="primary" size="small" :loading="ai.searching" @click="runSearch">
          {{ t('search' /* i18n: 搜索 */) }}
        </n-button>
        <label class="ai-min-score">
          <span>{{ t('minScore' /* i18n: 最低分 */) }}</span>
          <n-input-number
            v-model:value="minScore"
            size="small"
            :min="0"
            :max="1"
            :step="0.05"
            :show-button="false"
          />
        </label>
      </div>
      <div v-if="ai.recentQueries.length" class="ai-history">
        <span class="ai-muted">{{ t('recentSearches' /* i18n: 最近搜索 */) }}</span>
        <button
          v-for="item in ai.recentQueries"
          :key="item"
          type="button"
          class="ai-history__item"
          @click="useRecentQuery(item)"
        >
          {{ item }}
        </button>
        <button type="button" class="ai-history__clear" @click="ai.clearRecentQueries()">
          {{ t('clear2' /* i18n: 清除 */) }}
        </button>
      </div>
      <p v-if="indexJobActive" class="ai-muted">
        {{ t('indexIsRebuildingSearchWillBe' /* i18n: 索引重建中，完成后即可搜索。 */) }}
      </p>
      <p v-else-if="ai.jobActive" class="ai-muted">
        {{ t('anAiTaskIsRunningSearch' /* i18n: AI 任务运行中，暂不能开始搜索。 */) }}
      </p>
      <p class="ai-muted">
        {{ t('indexed' /* i18n: 已索引 */) }}
        {{
          t('hardcodedAIndexedOfTotal' /* i18n: {indexed} / {total} 张 */, {
            indexed: ai.results?.indexed ?? ai.indexed,
            total: ai.total,
          })
        }}
        <template v-if="ai.results">
          {{ t('match' /* i18n: · 匹配 */) }}
          {{
            t('hardcodedAMatchSummary' /* i18n: {matched} 张 · 显示 {returned} 张 */, {
              matched: ai.results.matched,
              returned: ai.results.returned,
            })
          }}
          <template v-if="ai.results.captionMatched">
            {{ t('captionHit' /* i18n: · 文案命中 */) }}
            {{
              t('hardcodedAImageCount' /* i18n: {count} 张 */, {
                count: ai.results.captionMatched,
              })
            }}
          </template>
          <template v-if="ai.results.filteredLowScore">
            {{ t('belowThreshold' /* i18n: · 低于阈值 */) }}
            {{
              t('hardcodedAImageCount' /* i18n: {count} 张 */, {
                count: ai.results.filteredLowScore,
              })
            }}
          </template>
          <template v-if="ai.results.feedbackAdjusted">
            {{ t('feedbackRerank' /* i18n: · 反馈重排 */) }}
            {{
              t('hardcodedAImageCount' /* i18n: {count} 张 */, {
                count: ai.results.feedbackAdjusted,
              })
            }}
          </template>
        </template>
      </p>
      <div v-if="ai.results?.filters.length" class="ai-filters">
        <n-tag v-for="filter in ai.results.filters" :key="filter" size="small" :bordered="false">
          {{ filter }}
        </n-tag>
      </div>

      <AIInsightPanel :insight="ai.results?.queryInsight ?? null" />

      <div v-if="ai.searching" class="ai-empty">
        <n-spin size="small" /> {{ t('computingSimilarity' /* i18n: 正在计算相似度 */) }}
      </div>
      <div v-else-if="ai.results?.items.length" class="ai-results">
        <div v-if="feedbackNotice" class="ai-feedback-notice">
          {{ feedbackNotice }}
        </div>
        <div v-for="(item, index) in ai.results.items" :key="item.id" class="ai-result-item">
          <button
            type="button"
            class="ai-result"
            :title="matchReason(ai.results.explanations[index])"
            @click="openResult(item)"
          >
            <img :src="resolveCardImageUrl(item)" :alt="item.title" loading="lazy" />
            <span class="ai-result__score">
              {{ searchScoreLabel(ai.results.scores[index] ?? 0) }}
            </span>
            <span class="ai-result__title">{{ item.title }}</span>
            <span v-if="matchReason(ai.results.explanations[index])" class="ai-result__why">
              {{ matchReason(ai.results.explanations[index]) }}
            </span>
          </button>
          <div class="ai-result__feedback">
            <button
              type="button"
              :class="{ 'is-relevant': feedbackMark(item) === 'relevant' }"
              :aria-pressed="feedbackMark(item) === 'relevant'"
              :title="
                feedbackMark(item) === 'relevant'
                  ? t('markedAsRelevantClickAgainTo' /* i18n: 已标为相关，再次点击取消 */)
                  : t('markAsRelevant' /* i18n: 标记为相关 */)
              "
              @click.stop="sendFeedback(item, index, 'relevant')"
            >
              {{ t('relevant' /* i18n: 相关 */) }}
            </button>
            <button
              type="button"
              :class="{ 'is-irrelevant': feedbackMark(item) === 'irrelevant' }"
              :aria-pressed="feedbackMark(item) === 'irrelevant'"
              :title="
                feedbackMark(item) === 'irrelevant'
                  ? t('markedAsIrrelevantClickAgainTo' /* i18n: 已标为不相关，再次点击取消 */)
                  : t('markAsIrrelevant' /* i18n: 标记为不相关 */)
              "
              @click.stop="sendFeedback(item, index, 'irrelevant')"
            >
              {{ t('irrelevant' /* i18n: 不相关 */) }}
            </button>
          </div>
          <p v-if="feedbackMark(item)" class="ai-result__feedback-state">
            {{
              feedbackMark(item) === 'relevant'
                ? t('markedAsRelevantClickAgainTo2' /* i18n: 已标为相关，再次点击可取消 */)
                : t('markedAsIrrelevantClickAgainTo2' /* i18n: 已标为不相关，再次点击可取消 */)
            }}
          </p>
        </div>
      </div>
      <div v-else-if="ai.results && ai.results.matched === 0" class="ai-empty">
        {{ t('noImagesMatchTheCurrentFilters' /* i18n: 没有符合当前特征的图片。 */) }}
      </div>
      <div v-else-if="ai.results" class="ai-empty">
        {{ t('noSimilarImagesFoundTryA' /* i18n: 没有找到相近图片，换一种说法试试。 */) }}
      </div>
      <div v-else class="ai-empty">
        {{ t('enterADescriptionToStartSearching' /* i18n: 输入描述后开始搜索。 */) }}
      </div>
    </template>

    <AISimilarPanel v-else-if="activeTab === 'similar'" :resource-id="similarResourceId" />
    <AISubtitlePanel v-else-if="activeTab === 'subtitles'" />

    <AIModelsPanel v-else-if="activeTab === 'models'" />

    <AIJobsPanel v-else-if="activeTab === 'jobs'" />

    <AISuggestionsPanel v-else-if="activeTab === 'suggestions'" @open="openSuggestion" />
  </div>
</template>

<script setup lang="ts">
import TaskProgress from '@/components/TaskProgress.vue'
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NButtonGroup, NCheckbox, NInput, NInputNumber, NSpin, NTag } from 'naive-ui'
import { useAIStore } from '@/application/stores/ai'
import { notify } from '@/application/notify'
import { openResource } from '@/infrastructure/consume/consumeResource'
import { resolveCardImageUrl } from '@/infrastructure/http'
import type { AISuggestionItem } from '@/infrastructure/http'
import type { Resource } from '@/domain'
import AISuggestionsPanel from '@/components/AISuggestionsPanel/index.vue'
import AIJobsPanel from '@/components/AI/AIJobsPanel.vue'
import AIModelsPanel from '@/components/AI/AIModelsPanel.vue'
import AISimilarPanel from '@/components/AI/AISimilarPanel.vue'
import AISubtitlePanel from '@/components/AI/AISubtitlePanel.vue'
import { matchReason, searchScoreLabel } from '@/domain/aiFormat'
const tabs = [
  {
    value: 'search',
    label: t('search' /* i18n: 搜索 */),
  },
  {
    value: 'similar',
    label: t('findSimilar' /* i18n: 找相似 */),
  },
  {
    value: 'models',
    label: t('models' /* i18n: 模型 */),
  },
  { value: 'subtitles', label: t('subtitleSearch' /* i18n: 字幕搜索 */) },
  {
    value: 'jobs',
    label: t('task' /* i18n: 任务 */),
  },
  {
    value: 'suggestions',
    label: t('recommended' /* i18n: 建议 */),
  },
] as const
const similarModes = [
  {
    value: 'auto',
    label: t('overall' /* i18n: 综合 */),
  },
  {
    value: 'semantic',
    label: t('semantic' /* i18n: 语义 */),
  },
  {
    value: 'duplicate',
    label: t('nearDuplicates' /* i18n: 近似重复 */),
  },
] as const
type TabValue = (typeof tabs)[number]['value']
const ai = useAIStore()
const route = useRoute()
const router = useRouter()
const activeTab = ref<TabValue>(readTab(route.query.tab))
const similarResourceId = computed(() => {
  const id = Number(route.query.resourceId)
  return Number.isFinite(id) && id > 0 ? id : null
})
const query = ref(String(route.query.q ?? ''))
const minScore = ref(0.2)
const feedbackMarks = ref<Record<string, 'relevant' | 'irrelevant'>>({})
const feedbackNotice = ref('')
watch(query, (value) => {
  const submitted = ai.results?.queryInsight?.raw ?? ''
  if (value.trim() !== submitted) {
    ai.clearResults()
    feedbackMarks.value = {}
    feedbackNotice.value = ''
  }
})
function readTab(value: unknown): TabValue {
  return tabs.some((tab) => tab.value === value) ? (value as TabValue) : 'search'
}
const statusLabel = computed(() => {
  if (ai.loading && !ai.status) return t('detecting' /* i18n: 检测中 */)
  if (ai.status?.dependencyReady === false) return t('missingDependencies' /* i18n: 依赖缺失 */)
  if (!ai.modelInstalled) return t('imageTextSearchReady' /* i18n: 文字搜索可用 */)
  if (ai.indexed > 0) return t('aiReady' /* i18n: AI 就绪 */)
  return t('waitingForIndex' /* i18n: 等待索引 */)
})
const statusTagType = computed(() => {
  if (!ai.modelInstalled || ai.status?.dependencyReady === false) return 'warning'
  if (ai.indexed > 0) return 'success'
  return 'info'
})
const installJobActive = computed(() => ai.job?.kind === 'install' && ai.jobActive)
const jobPercent = computed(() => ai.job?.percent ?? null)
const indexJobActive = computed(() => ai.job?.kind === 'index' && ai.jobActive)
const jobProgressText = computed(() => {
  const job = ai.job
  if (!job) return ''
  if (job.total > 0) return `${job.done}/${job.total}`
  return job.message || ''
})
function feedbackMark(item: Resource): 'relevant' | 'irrelevant' | undefined {
  return item.id == null ? undefined : feedbackMarks.value[item.id]
}
async function sendFeedback(
  item: Resource,
  index: number,
  action: 'relevant' | 'irrelevant',
): Promise<void> {
  const text = query.value.trim()
  if (!text || item.id == null) return
  const current = feedbackMarks.value[item.id]
  const cancel = current === action
  try {
    if (cancel) {
      await ai.removeFeedback(text, item.id)
      delete feedbackMarks.value[item.id]
      feedbackNotice.value =
        action === 'relevant'
          ? t('clearedRelevantMark' /* i18n: 已取消相关标记 */)
          : t('clearedIrrelevantMark' /* i18n: 已取消不相关标记 */)
      return
    }
    await ai.feedback(text, item.id, action, ai.results?.scores[index] ?? 0, index + 1)
    feedbackMarks.value[item.id] = action
    feedbackNotice.value =
      action === 'relevant'
        ? t('markedAsRelevantClickAgainTo3' /* i18n: 已标为相关，再点一次可取消 */)
        : t('markedAsIrrelevantClickAgainTo3' /* i18n: 已标为不相关，再点一次可取消 */)
  } catch {
    feedbackNotice.value = ''
  }
}
async function runSearch(): Promise<void> {
  await ai.search(query.value, 30, minScore.value)
  feedbackMarks.value = {
    ...(ai.results?.feedback ?? {}),
  }
  feedbackNotice.value = ''
}
async function install(): Promise<void> {
  if (ai.jobActive) return
  await ai.installModel()
}
async function buildIndex(full = false): Promise<void> {
  if (ai.jobActive) return
  await ai.buildIndex(full)
}
async function rebuildIndex(): Promise<void> {
  if (ai.jobActive) return
  if (
    !(await notify.confirm({
      title: t('rebuildIndex' /* i18n: 重建索引 */),
      content: t(
        'thisWillRebuildTheEntireClip' /* i18n: 将重建全部 CLIP 索引，图片较多时可能需要几分钟。继续？ */,
      ),
    }))
  )
    return
  await ai.buildIndex(true)
}
async function openSuggestion(item: AISuggestionItem): Promise<void> {
  await openResource({
    id: item.resourceId,
    type: 'image',
  })
}
async function useRecentQuery(value: string): Promise<void> {
  query.value = value
  await runSearch()
}
async function clearJobHistory(): Promise<void> {
  if (
    !(await notify.confirm({
      title: t('clearTaskHistory' /* i18n: 清空任务历史 */),
      content: t('clearAiTaskHistory' /* i18n: 确定清空 AI 任务历史？ */),
      level: 'warning',
    }))
  )
    return
  await ai.clearJobHistory()
}
function openResult(item: Resource): void {
  const ids = (ai.results?.items ?? []).flatMap((row) => (row.id == null ? [] : [row.id]))
  void openResource(item, {
    playlist: ids,
    pager: {
      hasMore: () => false,
      loadingMore: () => false,
      loadMore: async () => undefined,
      imageIds: () => ids,
    },
  })
}
watch(
  () => route.query.tab,
  (value) => {
    activeTab.value = readTab(value)
  },
)
watch(
  () => route.query.resourceId,
  (value) => {
    const id = Number(value)
    if (value && Number.isFinite(id) && id > 0) activeTab.value = 'similar'
  },
)
onMounted(async () => {
  await ai.refresh()
  await ai.refreshJobs()
  await ai.refreshSuggestions()
  await ai.refreshVLMRuntime()
  await ai.refreshPerformance()
  if (query.value) await runSearch()
})
</script>

<style scoped lang="less">
.ai-center {
  height: 100%;
  max-width: 1200px;
  margin: 0 auto;
  overflow: auto;
  padding: 20px;
}

.ai-center__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;

  h2 {
    margin: 0;
    font-size: 20px;
  }

  p {
    margin: 6px 0 0;
    color: var(--sm-color-text-muted);
    font-size: 12px;
  }
}

.ai-center__tabs {
  margin-top: 18px;
}

.ai-center__error {
  margin: 14px 0 0;
  padding: 8px 10px;
  border: 1px solid color-mix(in srgb, var(--sm-color-danger) 35%, transparent);
  border-radius: 8px;
  color: var(--sm-color-danger);
  font-size: 12px;
}

.ai-setup,
.ai-panel {
  margin-top: 14px;
  padding: 18px;
  border: 1px solid var(--sm-color-border);
  border-radius: 12px;
  background: var(--sm-color-bg-surface);
}

.ai-setup {
  h3 {
    margin: 0;
    font-size: 16px;
  }

  p {
    max-width: 620px;
    margin: 8px 0 14px;
    color: var(--sm-color-text-muted);
    font-size: 12px;
    line-height: 1.7;
  }
}

.ai-setup__actions,
.ai-panel__divider {
  height: 1px;
  margin: 16px 0;
  background: var(--sm-color-border);
}

.ai-panel__actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.ai-setup :deep(.n-progress),
.ai-panel__progress {
  margin-top: 12px;
}

.ai-panel__row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.ai-panel__actions {
  margin-top: 16px;
}

.ai-performance-modes {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
}

.ai-file-input {
  display: none;
}

.ai-similar-source {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-top: 14px;
  padding: 12px;
  border: 1px solid var(--sm-color-border);
  border-radius: 12px;
  background: var(--sm-color-bg-surface);

  img {
    width: 160px;
    height: 120px;
    object-fit: cover;
    border-radius: 8px;
    background: var(--sm-color-bg-muted);
  }
}

.ai-similar-modes {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  margin-top: 14px;
}

.ai-fusionbar {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 12px;
  padding: 10px 12px;
  border: 1px solid var(--sm-color-border);
  border-radius: 10px;
  background: var(--sm-color-bg-surface);

  :deep(.n-input) {
    flex: 1;
    min-width: 0;
  }
}

.ai-searchbar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 18px;
  padding: 12px;
  border: 1px solid var(--sm-color-border);
  border-radius: 10px;
  background: var(--sm-color-bg-surface);
}

.ai-min-score {
  display: flex;
  align-items: center;
  gap: 4px;
  color: var(--sm-color-text-muted);
  font-size: 11px;
  white-space: nowrap;

  :deep(.n-input-number) {
    width: 62px;
  }
}

.ai-runtime-hint {
  margin: 8px 0 0;
  padding: 8px 10px;
  border: 1px solid color-mix(in srgb, var(--sm-color-warning) 35%, transparent);
  border-radius: 8px;
  background: color-mix(in srgb, var(--sm-color-warning) 8%, transparent);
  color: var(--sm-color-text);
  font-size: 12px;
}

.ai-muted {
  margin: 8px 0 0;
  color: var(--sm-color-text-muted);
  font-size: 12px;
}

.ai-filters {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

.ai-history {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;

  .ai-runtime-hint {
    margin: 8px 0 0;
    padding: 8px 10px;
    border: 1px solid color-mix(in srgb, var(--sm-color-warning) 35%, transparent);
    border-radius: 8px;
    background: color-mix(in srgb, var(--sm-color-warning) 8%, transparent);
    color: var(--sm-color-text);
    font-size: 12px;
  }

  .ai-muted {
    margin: 0 4px 0 0;
  }
}

.ai-history__item,
.ai-history__clear {
  padding: 2px 8px;
  border: 1px solid var(--sm-color-border);
  border-radius: 999px;
  background: var(--sm-color-bg-surface);
  color: var(--sm-color-text);
  font-size: 11px;
  cursor: pointer;
}

.ai-history__item:hover {
  border-color: var(--sm-color-accent);
}

.ai-history__clear {
  border-color: transparent;
  color: var(--sm-color-text-muted);
}

.ai-model-list {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--sm-color-border);
}

.ai-model-row,
.ai-job-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid var(--sm-color-border);
}

.ai-model-row:last-child,
.ai-job-row:last-child {
  border-bottom: 0;
}

.ai-model-row__main,
.ai-job-row__main {
  flex: 1;
  min-width: 0;

  strong {
    display: block;
    font-size: 12px;
    overflow-wrap: anywhere;
  }

  .ai-runtime-hint {
    margin: 8px 0 0;
    padding: 8px 10px;
    border: 1px solid color-mix(in srgb, var(--sm-color-warning) 35%, transparent);
    border-radius: 8px;
    background: color-mix(in srgb, var(--sm-color-warning) 8%, transparent);
    color: var(--sm-color-text);
    font-size: 12px;
  }

  .ai-muted {
    margin: 4px 0 0;
  }
}

.ai-job-list {
  margin-top: 4px;
}

.ai-job-row__failed {
  color: var(--sm-color-danger);
  font-size: 11px;
}

.ai-results {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  align-items: start;
  gap: 12px;
  margin-top: 14px;
}

.ai-result-item {
  display: flex;
  flex-direction: column;
  min-width: 0;
  height: 100%;
}

.ai-result {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 6px;
  width: 100%;
  min-width: 0;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--sm-color-text);
  text-align: left;
  cursor: pointer;

  img {
    display: block;
    width: 100%;
    aspect-ratio: 4 / 3;
    object-fit: cover;
    border-radius: 8px;
    background: var(--sm-color-bg-muted);
  }

  &:hover img {
    outline: 2px solid var(--sm-color-accent);
    outline-offset: 2px;
  }
}

.ai-result__score {
  position: absolute;
  top: 6px;
  right: 6px;
  padding: 2px 6px;
  border-radius: 5px;
  background: rgb(0 0 0 / 62%);
  color: #fff;
  font-size: 10px;
}

.ai-result__title {
  overflow: hidden;
  width: 100%;
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ai-result__why {
  display: -webkit-box;
  overflow: hidden;
  color: var(--sm-color-text-muted);
  font-size: 10px;
  line-height: 1.45;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.ai-result__feedback {
  display: flex;
  gap: 6px;
  margin-top: 2px;

  button {
    padding: 1px 6px;
    border: 1px solid var(--sm-color-border);
    border-radius: 4px;
    background: transparent;
    color: var(--sm-color-text-muted);
    font-size: 10px;
    cursor: pointer;
  }

  button:hover,
  button.active {
    border-color: var(--sm-color-accent);
    color: var(--sm-color-text);
  }

  button.active {
    background: color-mix(in srgb, var(--sm-color-accent) 12%, transparent);
  }

  button.is-relevant {
    border-color: var(--sm-color-success);
    background: color-mix(in srgb, var(--sm-color-success) 12%, transparent);
    color: var(--sm-color-success);
  }

  button.is-irrelevant {
    border-color: var(--sm-color-danger);
    background: color-mix(in srgb, var(--sm-color-danger) 12%, transparent);
    color: var(--sm-color-danger);
  }
}

.ai-result__feedback-state {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: 10px;
  line-height: 1.4;
}

.ai-feedback-notice {
  grid-column: 1 / -1;
  padding: 4px 8px;
  border-radius: 4px;
  background: color-mix(in srgb, var(--sm-color-accent) 8%, transparent);
  color: var(--sm-color-text-muted);
  font-size: 11px;
}

.ai-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 220px;
  margin-top: 12px;
  border: 1px dashed var(--sm-color-border);
  border-radius: 10px;
  color: var(--sm-color-text-muted);
  font-size: 12px;
}
</style>
