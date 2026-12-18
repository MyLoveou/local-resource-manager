<template>
  <n-modal
    class="sm-dialog--md"
    :show="show"
    preset="card"
    :title="
      title ||
      (isSeason
        ? t('hardcodedCScrapeSeasonTitle' /* i18n: 刮削第 {season} 季 */, { season })
        : t('confirmMetadata' /* i18n: 确认元数据 */))
    "
    :header-style="{ fontSize: 'var(--sm-font-md)' }"
    :content-style="{ fontSize: 'var(--sm-font-base)' }"
    @update:show="onShow"
  >
    <div class="scrape-queue">
      <n-button v-if="resourceIds.length === 1" size="small" :disabled="busy" @click="undoText">{{
        t('undoTextScrape' /* i18n: 撤销上次标题和简介刮削 */)
      }}</n-button>
      <p v-if="statusText" class="sm-hint scrape-queue__status">
        {{ statusText }}
      </p>
      <div v-if="allowQuery" class="scrape-queue__bv">
        <n-input
          size="small"
          :placeholder="
            queryPlaceholder || t('bvNumberAvNumberVideoLink' /* i18n: BV号、av、视频链接或名称 */)
          "
          :value="queryInput"
          @update:value="queryInput = $event"
        />
        <n-button size="small" :disabled="busy" @click="research">
          {{ t('searchAgainWithThese' /* i18n: 按此重新搜索 */) }}
        </n-button>
      </div>
      <div class="scrape-queue__split">
        <div v-if="searching" class="scrape-cands scrape-cands--loading" aria-busy="true">
          <div class="scrape-cands__group">
            {{ t('searchingCandidates' /* i18n: 正在搜索候选 */) }}
          </div>
          <div v-for="i in 4" :key="i" class="scrape-cands__skeleton">
            <n-skeleton width="48px" height="72px" />
            <div class="scrape-cands__skeleton-copy">
              <n-skeleton text :width="'86%'" />
              <n-skeleton text :width="'52%'" />
            </div>
          </div>
        </div>
        <ScrapeCandidateList
          v-else-if="candidates.length"
          :candidates="candidates"
          :picked-id="pickedId"
          @pick="pickedId = $event"
        />
        <div v-else class="scrape-cands scrape-cands__empty" role="status">
          <span class="scrape-cands__empty-title">{{
            t('noCandidatesFound' /* i18n: 没有找到候选 */)
          }}</span>
          <span class="sm-hint">{{ statusText }}</span>
        </div>
        <div v-if="loadingPreview" class="scrape-fields scrape-fields--loading" aria-busy="true">
          <div class="scrape-loading__label">
            {{ t('loadingMetadata' /* i18n: 正在读取元数据 */) }}
          </div>
          <n-skeleton v-for="i in 5" :key="`row-${i}`" text />
          <n-skeleton width="72px" height="108px" />
        </div>
        <ScrapeApplyFields
          v-else-if="preview"
          :preview="preview"
          :picked-cover="pickedCover"
          :season-mode="isSeason"
          :apply-title="applyTitle"
          :apply-synopsis="applySynopsis"
          :apply-author="applyAuthor"
          :apply-tags="applyTags"
          :apply-catalog="applyCatalog"
          :apply-cover="applyCover"
          :replace-user-cover="replaceUserCover"
          @update:picked-cover="pickedCover = $event"
          @update:apply-title="applyTitle = $event"
          @update:apply-synopsis="applySynopsis = $event"
          @update:apply-author="applyAuthor = $event"
          @update:apply-tags="applyTags = $event"
          @update:apply-catalog="applyCatalog = $event"
          @update:apply-cover="applyCover = $event"
          @update:replace-user-cover="replaceUserCover = $event"
        />
        <div v-else class="scrape-fields scrape-fields__empty">
          {{
            candidates.length
              ? t('pickCandidateToPreview' /* i18n: 选择一个候选查看元数据 */)
              : t('waitingForSearch' /* i18n: 搜索完成后在这里选择候选 */)
          }}
        </div>
      </div>
      <p v-if="preview && !hasApply" class="sm-hint scrape-queue__status">
        {{ t('selectAtLeastOneFieldTo' /* i18n: 至少选择一项写入 */) }}
      </p>
    </div>
    <template #footer>
      <div class="sm-actions scrape-queue__footer">
        <n-button v-if="!isSeason" size="small" :disabled="busy" @click="skipAll">
          {{ t('skipAll' /* i18n: 全部跳过 */) }}
        </n-button>
        <n-button v-if="!isSeason" size="small" :disabled="busy" @click="skipOne">
          {{ t('skip' /* i18n: 跳过 */) }}
        </n-button>
        <n-button
          size="small"
          type="primary"
          :loading="busy"
          :disabled="!canConfirm"
          @click="confirmOne"
        >
          {{ t('confirm' /* i18n: 确认 */) }}
        </n-button>
      </div>
    </template>
  </n-modal>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, onUnmounted, ref, watch } from 'vue'
import { NButton, NInput, NModal, NSkeleton } from 'naive-ui'
import { notify } from '@/application/notify'
import {
  createScrapeJob,
  getLatestScrapeJob,
  getScrapeJob,
  listScrapeCandidates,
  previewScrapeCandidate,
  selectScrapeCandidate,
} from '@/infrastructure/http/scrape'
import { invalidateResourceCache, invalidateTags } from '@/infrastructure/http'
import { useLibraryStore } from '@/application/stores/library'
import type { Candidate, ScrapeJob, ScrapePreview } from '@/domain'
import ScrapeCandidateList from './ScrapeCandidateList.vue'
import ScrapeApplyFields from './ScrapeApplyFields.vue'
const props = defineProps<{
  show: boolean
  resourceIds: number[]
  force?: boolean
  preferLatest?: boolean
  /** 目标季；给定后预览与写入都按季走 */
  season?: number | null
  /** 弹窗标题；不传按目标自动生成 */
  title?: string
  /** 是否显示搜索词输入 */
  allowQuery?: boolean
  queryPlaceholder?: string
  queryEmptyHint?: string
  initialQuery?: string
}>()
const emit = defineEmits<{
  'update:show': [boolean]
  applied: []
}>()
import { undoScrapedText } from '@/hooks/useScrapeUndo'
import { useScrapeUndoNotice } from '@/hooks/useScrapeUndoNotice'
const library = useLibraryStore()
const undoNotice = useScrapeUndoNotice(() => props.season)
async function undoText() {
  busy.value = true
  try {
    const { restored, skipped } = await undoScrapedText(props.resourceIds[0], props.season)
    notify.toast.info(
      restored.length || skipped.length
        ? t('scrapeUndoSummary' /* i18n: 已撤销：恢复 {name1} 个字段，跳过 {name2} 个 */, {
            name1: restored.length,
            name2: skipped.length,
          })
        : t('noScrapeTextRestored' /* i18n: 没有可恢复的文案 */),
    )
    emit('applied')
  } catch (e) {
    notify.toast.error(String(e))
  } finally {
    busy.value = false
  }
}
const queue = ref<number[]>([])
const index = ref(0)
const job = ref<ScrapeJob | null>(null)
const candidates = ref<Candidate[]>([])
const pickedId = ref<number | null>(null)
const preview = ref<ScrapePreview | null>(null)
const pickedCover = ref<string | null>(null)
const applyTitle = ref(true)
const applySynopsis = ref(true)
const applyAuthor = ref(false)
const applyTags = ref(true)
const applyCatalog = ref(true)
const applyCover = ref(true)
const replaceUserCover = ref(false)
const busy = ref(false)
const searching = ref(false)
const loadingPreview = ref(false)
const statusText = ref('')
const queryInput = ref('')
let pollTimer: ReturnType<typeof setTimeout> | undefined
let gen = 0
const isSeason = computed(() => props.season != null)
const hasApply = computed(() => {
  if (isSeason.value)
    return applyTitle.value || applySynopsis.value || applyCatalog.value || applyCover.value
  return (
    applyTitle.value ||
    applySynopsis.value ||
    applyAuthor.value ||
    applyTags.value ||
    applyCatalog.value ||
    applyCover.value
  )
})
const canConfirm = computed(
  () => pickedId.value != null && job.value?.status === 'done' && hasApply.value && !busy.value,
)
function onShow(next: boolean): void {
  emit('update:show', next)
}
function clearPoll(): void {
  if (pollTimer) {
    clearTimeout(pollTimer)
    pollTimer = undefined
  }
}
function skipAll(): void {
  gen += 1
  clearPoll()
  busy.value = false
  emit('update:show', false)
}
async function skipOne(): Promise<void> {
  await advance()
}
async function advance(): Promise<void> {
  clearPoll()
  gen += 1
  index.value += 1
  pickedId.value = null
  preview.value = null
  pickedCover.value = null
  candidates.value = []
  job.value = null
  searching.value = false
  loadingPreview.value = false
  if (index.value >= queue.value.length) {
    busy.value = false
    emit('update:show', false)
    return
  }
  await loadCurrent()
}
async function loadPreview(candidateId: number): Promise<void> {
  const jobId = job.value?.id
  if (jobId == null) return
  const mine = gen
  loadingPreview.value = true
  try {
    const row = await previewScrapeCandidate(jobId, candidateId)
    if (mine !== gen || job.value?.id !== jobId || pickedId.value !== candidateId) return
    preview.value = row
    pickedCover.value = row.coverUrls[0] ?? null
    applyTitle.value = true
    applySynopsis.value = Boolean(row.synopsis)
    applyAuthor.value =
      !isSeason.value && !(row.current?.author || '').trim() && Boolean(row.author)
    applyTags.value = !isSeason.value && row.tags.length > 0
    applyCatalog.value = true
    applyCover.value = row.coverUrls.length > 0
    replaceUserCover.value = false
  } catch (err) {
    if (mine !== gen) return
    preview.value = null
    notify.fromError(err, {
      context: t('coverPreview' /* i18n: 封面预览 */),
    })
  } finally {
    if (mine === gen && pickedId.value === candidateId) loadingPreview.value = false
  }
}
async function confirmOne(): Promise<void> {
  if (job.value?.id == null || pickedId.value == null) return
  const mine = gen
  busy.value = true
  try {
    await selectScrapeCandidate(job.value.id, {
      candidateId: pickedId.value,
      season: props.season ?? undefined,
      coverUrl: pickedCover.value,
      applyTitle: applyTitle.value,
      applySynopsis: applySynopsis.value,
      applyAuthor: applyAuthor.value,
      applyTags: applyTags.value,
      applyCatalog: applyCatalog.value,
      applyCover: applyCover.value,
      replaceUserCover: replaceUserCover.value,
    })
    if (mine !== gen) return
    invalidateResourceCache()
    invalidateTags()
    library.invalidate({
      resources: true,
      categories: true,
      home: true,
      tags: true,
    })
    const successText = isSeason.value
      ? t('wroteSeasonName1' /* i18n: 已写入第 {name1} 季 */, { name1: props.season })
      : t('metadataWritten' /* i18n: 已写入元数据 */)
    // 成功提示挂 30 秒撤销按钮，避免只靠弹窗顶部那个按钮
    undoNotice.showUndoNotice(queue.value[index.value] ?? props.resourceIds[0], successText)
    emit('applied')
    await advance()
  } catch (err) {
    if (mine !== gen) return
    notify.fromError(err, {
      context: t('backfillMetadata' /* i18n: 回填元数据 */),
    })
    busy.value = false
  }
}
async function loadCurrent(): Promise<void> {
  const mine = gen
  const resourceId = queue.value[index.value]
  if (resourceId == null) return
  statusText.value = t('itemName1Name2' /* i18n: 第 {name1} / {name2} 条 */, {
    name1: index.value + 1,
    name2: queue.value.length,
  })
  busy.value = true
  searching.value = true
  preview.value = null
  pickedId.value = null
  pickedCover.value = null
  applyCover.value = true
  replaceUserCover.value = false
  try {
    const typed = props.allowQuery ? queryInput.value.trim() : ''
    if (typed) {
      job.value = await createScrapeJob(resourceId, true, typed, props.season)
    } else if (props.preferLatest && props.force !== true) {
      job.value = await getLatestScrapeJob(resourceId, props.season)
    } else {
      job.value = await createScrapeJob(resourceId, props.force === true, undefined, props.season)
    }
    if (mine !== gen) return
    if (job.value.id == null) {
      busy.value = false
      statusText.value = t('invalidTask' /* i18n: 任务无效 */)
      return
    }
    await waitUntilSettled(job.value.id, mine)
  } catch (err) {
    if (mine !== gen) return
    statusText.value = err instanceof Error ? err.message : t('searchFailed' /* i18n: 搜索失败 */)
    busy.value = false
  } finally {
    if (mine === gen) searching.value = false
  }
}
async function waitUntilSettled(jobId: number, mine: number): Promise<void> {
  clearPoll()
  const tick = async (): Promise<void> => {
    if (mine !== gen) return
    try {
      const row = await getScrapeJob(jobId)
      if (mine !== gen) return
      job.value = row
      if (row.status === 'queued' || row.status === 'running') {
        statusText.value = t(
          'itemName1Name2Searching' /* i18n: 第 {name1} / {name2} 条 · 搜索中 */,
          {
            name1: index.value + 1,
            name2: queue.value.length,
          },
        )
        pollTimer = setTimeout(() => void tick(), 400)
        return
      }
      busy.value = false
      if (row.status === 'failed') {
        statusText.value = row.error || t('searchFailed' /* i18n: 搜索失败 */)
        candidates.value = []
        return
      }
      candidates.value = await listScrapeCandidates(jobId)
      if (mine !== gen) return
      const firstId = candidates.value.find((item) => item.id != null)?.id ?? null
      pickedId.value = firstId
      if (candidates.value.length === 0) {
        statusText.value = t(
          'itemName1Name2NoCandidates' /* i18n: 第 {name1} / {name2} 条 · 无候选 */,
          {
            name1: index.value + 1,
            name2: queue.value.length,
          },
        )
      } else {
        statusText.value = t('itemName1Name2' /* i18n: 第 {name1} / {name2} 条 */, {
          name1: index.value + 1,
          name2: queue.value.length,
        })
      }
    } catch (err) {
      if (mine !== gen) return
      busy.value = false
      statusText.value = err instanceof Error ? err.message : t('searchFailed' /* i18n: 搜索失败 */)
    }
  }
  await tick()
}
watch(pickedId, (id) => {
  preview.value = null
  pickedCover.value = null
  if (id == null || job.value?.id == null) {
    loadingPreview.value = false
    return
  }
  void loadPreview(id)
})
async function research(): Promise<void> {
  const resourceId = queue.value[index.value]
  const typed = queryInput.value.trim()
  if (resourceId == null || !typed) {
    notify.toast.warning(
      props.queryEmptyHint || t('enterABvNumberLinkOr' /* i18n: 请填写 BV 号、链接或视频名称 */),
    )
    return
  }
  clearPoll()
  gen += 1
  const mine = gen
  busy.value = true
  searching.value = true
  preview.value = null
  pickedId.value = null
  pickedCover.value = null
  candidates.value = []
  try {
    job.value = await createScrapeJob(resourceId, true, typed, props.season)
    if (mine !== gen) return
    if (job.value.id == null) {
      busy.value = false
      statusText.value = t('invalidTask' /* i18n: 任务无效 */)
      return
    }
    await waitUntilSettled(job.value.id, mine)
  } catch (err) {
    if (mine !== gen) return
    statusText.value = err instanceof Error ? err.message : t('searchFailed' /* i18n: 搜索失败 */)
    busy.value = false
  } finally {
    if (mine === gen) searching.value = false
  }
}
watch(
  () =>
    [
      props.show,
      props.force,
      props.preferLatest,
      props.season,
      props.resourceIds.join(','),
    ] as const,
  () => {
    clearPoll()
    gen += 1
    if (!props.show) {
      queue.value = []
      job.value = null
      candidates.value = []
      preview.value = null
      pickedId.value = null
      pickedCover.value = null
      busy.value = false
      searching.value = false
      loadingPreview.value = false
      return
    }
    queryInput.value = props.initialQuery ?? ''
    queue.value = [...props.resourceIds]
    index.value = 0
    void loadCurrent()
  },
)
onUnmounted(() => {
  gen += 1
  clearPoll()
})
</script>

<style scoped lang="less">
.scrape-queue {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
}

.scrape-queue__bv {
  display: flex;
  gap: var(--sm-space-2);
  align-items: center;
}

.scrape-queue__status {
  margin: 0;
}

.scrape-queue__split {
  display: flex;
  gap: var(--sm-space-3);
  align-items: stretch;
  height: min(70vh, 520px);
  min-height: 0;
  overflow: hidden;
}

.scrape-cands {
  display: flex;
  flex-direction: column;
  gap: 6px;
  width: 240px;
  flex-shrink: 0;
  min-height: 0;
  overflow: auto;
  padding: 2px;
}

.scrape-cands__group {
  margin-top: 4px;
  font-size: var(--sm-font-xs);
  font-weight: 600;
  color: var(--sm-color-text-muted);
}

.scrape-cands__skeleton {
  display: flex;
  gap: 8px;
  padding: 6px;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
}

.scrape-cands__skeleton-copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 8px;
  padding-top: 4px;
  min-width: 0;
}

.scrape-cands__empty {
  justify-content: center;
  align-items: center;
  gap: var(--sm-space-2);
  text-align: center;
}

.scrape-cands__empty-title {
  font-size: var(--sm-font-base);
  color: var(--sm-color-text);
}

.scrape-fields,
.scrape-fields--loading {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-3);
  flex: 1;
  min-width: 0;
  min-height: 0;
  overflow: auto;
}

.scrape-loading__label {
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}

.scrape-fields__empty {
  justify-content: center;
  align-items: center;
  text-align: center;
  font-size: var(--sm-font-base);
  color: var(--sm-color-text-muted);
}

.scrape-queue__footer {
  justify-content: flex-end;
}
</style>
