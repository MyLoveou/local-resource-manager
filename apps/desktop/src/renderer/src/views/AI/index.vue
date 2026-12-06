<template>
  <div class="sm-page ai-center">
    <header class="sm-page__head">
      <div>
        <h2 class="sm-page__title">{{ t('aiCenter' /* i18n: AI 中心 */) }}</h2>
        <p class="sm-page__desc">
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

    <div class="sm-actions">
      <n-button-group size="small">
        <n-button
          v-for="tab in tabs"
          :key="tab.value"
          :type="activeTab === tab.value ? 'primary' : 'default'"
          @click="activeTab = tab.value"
        >
          {{ tab.label }}
        </n-button>
      </n-button-group>
    </div>

    <p v-if="ai.error" class="sm-error-text" role="alert">
      {{ ai.error }}
    </p>

    <template v-if="activeTab === 'search'">
      <AIReadinessPanels
        :model-installed="ai.modelInstalled"
        :can-search="ai.canSearch"
        :total="ai.total"
        :indexed-count="ai.indexed"
        :job-active="ai.jobActive"
        :install-job-active="installJobActive"
        :index-job-active="indexJobActive"
        :job-percent="jobPercent"
        :job-progress-text="jobProgressText"
        @install="install"
        @index="buildIndex(false)"
        @rebuild="rebuildIndex"
      />

      <section class="sm-panel">
        <div class="sm-panel__head">
          <h3 class="sm-panel__title">{{ t('search' /* i18n: 搜索 */) }}</h3>
        </div>
        <div class="sm-actions">
          <n-input
            v-model:value="query"
            class="ai-searchbar__input"
            size="small"
            clearable
            :placeholder="t('searchImagesByText' /* i18n: 搜索图片文字、标题、标签或画面描述 */)"
            @keydown.enter.prevent="runSearch"
          />
          <n-button type="primary" size="small" :loading="ai.searching" @click="runSearch">
            {{ t('search' /* i18n: 搜索 */) }}
          </n-button>
        </div>
        <div class="sm-form-row">
          <span class="sm-form-row__label">{{ t('minScore' /* i18n: 最低分 */) }}</span>
          <n-input-number
            v-model:value="minScore"
            class="ai-searchbar__score"
            size="small"
            :min="0"
            :max="1"
            :step="0.05"
            :show-button="false"
          />
        </div>
        <div v-if="ai.recentQueries.length" class="sm-actions">
          <span class="sm-hint">{{ t('recentSearches' /* i18n: 最近搜索 */) }}</span>
          <n-button
            v-for="item in ai.recentQueries"
            :key="item"
            size="tiny"
            tertiary
            @click="useRecentQuery(item)"
          >
            {{ item }}
          </n-button>
          <n-button size="tiny" tertiary @click="ai.clearRecentQueries()">
            {{ t('clear2' /* i18n: 清除 */) }}
          </n-button>
        </div>
        <p v-if="indexJobActive" class="sm-hint">
          {{ t('indexIsRebuildingSearchWillBe' /* i18n: 索引重建中，完成后即可搜索。 */) }}
        </p>
        <p v-else-if="ai.jobActive" class="sm-hint">
          {{ t('anAiTaskIsRunningSearch' /* i18n: AI 任务运行中，暂不能开始搜索。 */) }}
        </p>
        <p class="sm-hint">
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
        <div v-if="ai.results?.filters.length" class="sm-actions">
          <n-tag v-for="filter in ai.results.filters" :key="filter" size="small" :bordered="false">
            {{ filter }}
          </n-tag>
        </div>
      </section>

      <AIInsightPanel :insight="ai.results?.queryInsight ?? null" />

      <section v-if="ai.searching" class="sm-panel">
        <div class="sm-empty">
          <n-spin size="small" /> {{ t('computingSimilarity' /* i18n: 正在计算相似度 */) }}
        </div>
      </section>
      <section v-else-if="ai.results?.items.length" class="sm-panel">
        <div class="sm-panel__head">
          <h3 class="sm-panel__title">{{ t('searchResults' /* i18n: 搜索结果 */) }}</h3>
        </div>
        <p v-if="feedbackNotice" class="sm-hint" role="status">
          {{ feedbackNotice }}
        </p>
        <div class="ai-results">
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
              <n-button
                size="tiny"
                tertiary
                :type="feedbackMark(item) === 'relevant' ? 'primary' : 'default'"
                :aria-pressed="feedbackMark(item) === 'relevant'"
                :title="
                  feedbackMark(item) === 'relevant'
                    ? t('markedAsRelevantClickAgainTo' /* i18n: 已标为相关，再次点击取消 */)
                    : t('markAsRelevant' /* i18n: 标记为相关 */)
                "
                @click.stop="sendFeedback(item, index, 'relevant')"
              >
                {{ t('relevant' /* i18n: 相关 */) }}
              </n-button>
              <n-button
                size="tiny"
                tertiary
                :type="feedbackMark(item) === 'irrelevant' ? 'primary' : 'default'"
                :aria-pressed="feedbackMark(item) === 'irrelevant'"
                :title="
                  feedbackMark(item) === 'irrelevant'
                    ? t('markedAsIrrelevantClickAgainTo' /* i18n: 已标为不相关，再次点击取消 */)
                    : t('markAsIrrelevant' /* i18n: 标记为不相关 */)
                "
                @click.stop="sendFeedback(item, index, 'irrelevant')"
              >
                {{ t('irrelevant' /* i18n: 不相关 */) }}
              </n-button>
            </div>
            <p v-if="feedbackMark(item)" class="sm-hint">
              {{
                feedbackMark(item) === 'relevant'
                  ? t('markedAsRelevantClickAgainTo2' /* i18n: 已标为相关，再次点击可取消 */)
                  : t('markedAsIrrelevantClickAgainTo2' /* i18n: 已标为不相关，再次点击可取消 */)
              }}
            </p>
          </div>
        </div>
      </section>
      <section v-else-if="ai.results && ai.results.matched === 0" class="sm-panel">
        <div class="sm-empty">
          {{ t('noImagesMatchTheCurrentFilters' /* i18n: 没有符合当前特征的图片。 */) }}
        </div>
      </section>
      <section v-else-if="ai.results" class="sm-panel">
        <div class="sm-empty">
          {{ t('noSimilarImagesFoundTryA' /* i18n: 没有找到相近图片，换一种说法试试。 */) }}
        </div>
      </section>
      <section v-else class="sm-panel">
        <div class="sm-empty">
          {{ t('enterADescriptionToStartSearching' /* i18n: 输入描述后开始搜索。 */) }}
        </div>
      </section>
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
import AIInsightPanel from '@/components/AIInsightPanel/index.vue'
import AIJobsPanel from '@/components/AI/AIJobsPanel.vue'
import AIReadinessPanels from './AIReadinessPanels.vue'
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
@import '../../components/AI/ai-shared.less';

.ai-center {
  width: 100%;
  max-width: 1200px;
  height: 100%;
  margin: 0 auto;
}

.ai-searchbar__input {
  flex: 1;
  min-width: 0;
}

.ai-searchbar__score {
  width: 88px;
}

.ai-result-item {
  display: flex;
  flex-direction: column;
  min-width: 0;
  height: 100%;
}

.ai-result__feedback {
  display: flex;
  gap: var(--sm-space-2);
  margin-top: var(--sm-space-2);
}
</style>
