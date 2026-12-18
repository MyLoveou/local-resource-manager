<template>
  <n-modal
    class="sm-dialog--lg"
    :show="visible"
    preset="card"
    :title="t('import' /* i18n: 导入 */)"
    :header-style="{ fontSize: 'var(--sm-font-md)' }"
    :content-style="{ fontSize: 'var(--sm-font-base)' }"
    :mask-closable="!busy"
    :closable="!busy"
    @update:show="onShow"
  >
    <div v-if="step === 'type'" class="wizard-step">
      <div class="type-head">
        <div>
          <p class="sm-hint type-head__hint">
            {{ t('selectResourceTypesToImport' /* i18n: 选择要导入的资源类型 */) }}
          </p>
          <p class="type-head__sub">
            {{ t('importTypeHint' /* i18n: 选择资源类型后继续，下一步再选择文件或文件夹 */) }}
          </p>
        </div>
        <n-input
          v-model:value="typeQuery"
          size="small"
          clearable
          class="type-head__search"
          :placeholder="t('importTypeSearch' /* i18n: 搜索资源类型 */)"
        />
      </div>
      <div class="type-scroll">
        <div v-for="group in typeGroups" :key="group.id" class="type-group">
          <div class="type-group__label">{{ group.label }}</div>
          <div class="type-grid">
            <button
              v-for="item in group.items"
              :key="item.value"
              type="button"
              class="type-card"
              :class="{ 'is-active': resourceType === item.value }"
              :title="`${item.label} · ${typeMeta(item.value)}`"
              @click="selectType(item.value)"
              @dblclick="selectTypeAndContinue(item.value)"
            >
              <span class="type-card__icon">{{ iconFor(item.value) }}</span>
              <span class="type-card__text">
                <strong>{{ item.label }}</strong>
                <small>{{ typeMeta(item.value) }}</small>
              </span>
              <span v-if="resourceType === item.value" class="type-card__check">✓</span>
            </button>
          </div>
        </div>
        <p v-if="!typeGroups.length" class="type-empty">
          {{ t('importTypeNoMatch' /* i18n: 没有匹配的资源类型 */) }}
        </p>
      </div>
      <div class="sm-actions wizard__actions">
        <n-button type="primary" @click="goSource">
          {{ t('next2' /* i18n: 下一步 */) }}
        </n-button>
      </div>
    </div>

    <div v-else-if="step === 'source'" class="wizard-step">
      <p class="sm-hint">
        {{ t('selectSource' /* i18n: 选择来源 */) }}
      </p>
      <n-radio-group v-model:value="sourceKind">
        <n-space>
          <n-radio v-if="allowsFileSource(resourceType)" :value="SourceKind.FILE">
            {{ t('files' /* i18n: 文件 */) }}
          </n-radio>
          <n-radio :value="SourceKind.DIRECTORY">
            {{ t('folder' /* i18n: 文件夹 */) }}
          </n-radio>
        </n-space>
      </n-radio-group>
      <template v-if="allowsMultipleStorage">
        <p class="sm-hint">
          {{ t('libraryImportMethod' /* i18n: 入库方式 */) }}
        </p>
        <n-radio-group v-model:value="storageKind">
          <n-space vertical>
            <n-radio value="indexed">
              {{
                t('scanAndRegisterNoFileCopy' /* i18n: 扫描登记（不复制文件，适合已安装游戏） */)
              }}
            </n-radio>
            <n-radio value="owned">
              {{ t('copyIntoLibraryPortableSmallGames' /* i18n: 复制进库（便携小游戏） */) }}
            </n-radio>
          </n-space>
        </n-radio-group>
      </template>
      <div v-if="supportsPhotoViews" class="timeline-toggle">
        <n-checkbox
          :checked="timelineVisible"
          :disabled="busy"
          @update:checked="(checked: boolean) => (timelineVisible = checked)"
        >
          {{ t('addToTimelineByCaptureTime' /* i18n: 计入时间线（默认按拍摄时间） */) }}
        </n-checkbox>
      </div>
      <div v-if="supportsPhotoViews" class="timeline-toggle">
        <n-checkbox
          :checked="mapVisible"
          :disabled="busy"
          @update:checked="(checked: boolean) => (mapVisible = checked)"
        >
          {{ t('addToMapRequiresGps' /* i18n: 加入地图（需要 GPS） */) }}
        </n-checkbox>
      </div>
      <div class="timeline-toggle">
        <n-checkbox
          :checked="aiTitle"
          :disabled="busy || savingPolicy || editing"
          @update:checked="onAiTitleChange"
        >
          {{
            needsPlan
              ? t('useAiToPlanSeriesImport' /* i18n: 用 AI 整理标题和季集（失败时使用规则） */)
              : t(
                  'cleanTitlesWithAiSkippedAutomatically' /* i18n: 用 AI 清洗标题（模型不可用时自动跳过） */,
                )
          }}
        </n-checkbox>
      </div>
      <p class="sm-hint">
        {{ t('organizeInfoOptionalAppliedToThe' /* i18n: 整理信息（可选，应用整批） */) }}
      </p>
      <div class="sm-form-row">
        <span class="sm-form-row__label">{{ t('category' /* i18n: 分类 */) }}</span>
        <n-select
          v-model:value="categoryIds"
          multiple
          filterable
          clearable
          :placeholder="t('addToCategoryAfterImport' /* i18n: 导入后加入分类 */)"
          :options="categoryOptions"
          :disabled="busy"
        />
      </div>
      <div class="sm-form-row">
        <span class="sm-form-row__label">{{ t('tags' /* i18n: 标签 */) }}</span>
        <n-select
          v-model:value="tagIds"
          multiple
          filterable
          clearable
          :placeholder="t('addTagsAfterImport' /* i18n: 导入后添加标签 */)"
          :options="tagOptions"
          :disabled="busy"
        />
      </div>
      <ImportRulesPanel v-if="!editing && !busy" @saved="preview = null" />
      <ImportPlanEditor
        v-if="preview && editing"
        :key="preview.draftId ?? ''"
        :plan="preview"
        @cancel="editingDraft = null"
        @revised="adoptRevision"
      />
      <template v-else-if="preview">
        <ImportPlanPreview :plan="preview" :path="previewPath" />
        <n-button
          v-if="preview.draftId"
          :disabled="busy || savingPolicy"
          @click="editingDraft = preview.draftId"
        >
          {{ t('editFileAssignments' /* i18n: 调整文件归属 */) }}
        </n-button>
      </template>
      <p v-if="errorMessage" class="sm-error-text wizard-source-error" role="alert">
        {{ errorMessage }}
      </p>
      <p v-if="busy && needsPlan" class="sm-hint" role="status">
        {{ t('buildingImportPlan' /* i18n: 正在识别目录结构并检查重复文件 */) }}
      </p>
      <div v-if="!editing" class="sm-actions wizard__actions">
        <n-button :disabled="busy" @click="step = 'type'">
          {{ t('back' /* i18n: 上一步 */) }}
        </n-button>
        <n-button
          v-if="needsPlan && preview?.planId"
          :disabled="busy || savingPolicy"
          @click="previewStructure"
        >
          {{ t('selectAnotherDirectory' /* i18n: 重新选择目录 */) }}
        </n-button>
        <n-button type="primary" :disabled="busy || savingPolicy" @click="pickAndImport">
          {{
            needsPlan
              ? preview?.planId
                ? t('confirmImportPlan' /* i18n: 确认导入 */)
                : t('selectAndPreviewImport' /* i18n: 选择目录并预览 */)
              : t('selectAndImport' /* i18n: 选择并导入 */)
          }}
        </n-button>
      </div>
    </div>

    <div v-else class="wizard-step">
      <p class="sm-hint">
        {{ phaseLabel }}
      </p>
      <TaskProgress type="line" :percentage="percent" :processing="busy" />
      <p v-if="speedLabel" class="sm-hint">
        {{ speedLabel }}
      </p>
      <p v-if="job" class="sm-hint">
        {{ t('new' /* i18n: 新增 */) }} {{ job.imported }} ·
        {{
          t('hardcodedCSkippedDuplicates' /* i18n: 跳过重复 {count} */, {
            count: job.skippedDuplicate,
          })
        }}
        ·
        {{ t('hardcodedCErrorCount' /* i18n: 错误 {count} */, { count: job.skippedError }) }}
      </p>
      <p v-if="job?.message" :class="job.code ? 'sm-error-text' : 'sm-hint'">
        {{ job.message }}
      </p>
      <ul
        v-if="job?.details?.length"
        class="details"
        tabindex="0"
        :aria-label="t('importDetails' /* i18n: 导入说明明细 */)"
      >
        <li v-for="(line, index) in job.details" :key="index">
          {{ line }}
        </li>
      </ul>
      <p v-if="errorMessage" class="sm-error-text">
        {{ errorMessage }}
      </p>
      <div class="sm-actions wizard__actions">
        <span v-if="busy && (cancelling || job?.cancelRequested)" class="sm-hint">
          {{ t('finishingCurrentImport' /* i18n: 正在结束已开始的导入项… */) }}
        </span>
        <n-button v-else-if="busy && job?.cancelable" @click="cancelImport">
          {{ t('cancel' /* i18n: 取消 */) }}
        </n-button>
        <n-button v-if="job?.status === 'done'" :disabled="busy" @click="reviewOpen = true">
          {{ t('viewSuggestions' /* i18n: 查看建议 */) }}
        </n-button>
        <n-button :disabled="busy" @click="close">
          {{ t('done' /* i18n: 完成 */) }}
        </n-button>
      </div>
    </div>
    <SuggestionReview v-model:show="reviewOpen" :job-id="job?.jobId ?? null" />
  </n-modal>
</template>

<script setup lang="ts">
import TaskProgress from '@/components/TaskProgress.vue'
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, onMounted, ref } from 'vue'
import { NModal, NButton, NCheckbox, NInput, NRadio, NRadioGroup, NSelect, NSpace } from 'naive-ui'
import { notify } from '@/application/notify'
import SuggestionReview from '@/components/SuggestionReview/index.vue'
import ImportPlanPreview from './ImportPlanPreview.vue'
import ImportPlanEditor from './ImportPlanEditor.vue'
import ImportRulesPanel from './ImportRulesPanel.vue'
import type { ImportPreview } from '@/hooks/useLibraryImport'
import { getImportSettings, saveImportSettings } from '@/infrastructure/http/suggestions'
import { ENABLED_IMPORT_TYPES, useLibraryImport } from '@/hooks/useLibraryImport'
import { profileFor, SourceKind } from '@/domain'
import type { ResourceType } from '@/domain'
import { useSectionVisibility } from '@/hooks/useSectionVisibility'
const {
  visible,
  step,
  resourceType,
  sourceKind,
  storageKind,
  timelineVisible,
  mapVisible,
  supportsPhotoViews,
  categoryIds,
  tagIds,
  categoryOptions,
  tagOptions,
  job,
  busy,
  cancelling,
  cancelImport,
  errorMessage,
  allowsFileSource,
  allowsMultipleStorage,
  open,
  close,
  goSource,
  pickAndImport,
  preview,
  previewPath,
  needsPlan,
  previewStructure,
} = useLibraryImport()
const typeQuery = ref('')
const TYPE_ICONS: Record<string, string> = {
  image: '🖼️',
  video: '🎬',
  movie: '🎞️',
  anime: '📺',
  av: '🎬',
  audio: '🎵',
  novel: '📖',
  game: '🎮',
  model: '🧊',
  comic: '📚',
}
const TYPE_GROUP_DEFS: { id: string; labelKey: string; types: string[] }[] = [
  { id: 'text', labelKey: 'importTypeGroupText', types: ['novel', 'comic'] },
  {
    id: 'media',
    labelKey: 'importTypeGroupMedia',
    types: ['image', 'video', 'movie', 'anime', 'av', 'audio'],
  },
  { id: 'other', labelKey: 'importTypeGroupOther', types: ['model', 'game'] },
]
interface ImportTypeGroup {
  id: string
  label: string
  items: (typeof ENABLED_IMPORT_TYPES)[number][]
}
const sectionVisibility = useSectionVisibility()
const typeGroups = computed<ImportTypeGroup[]>(() => {
  const keyword = typeQuery.value.trim().toLowerCase()
  const matched = ENABLED_IMPORT_TYPES.filter((item) => {
    if (!sectionVisibility.isTypeVisible(item.value)) return false
    if (!keyword) return true
    const extensions = profileFor(item.value)?.extensions ?? []
    return `${item.label} ${item.value} ${extensions.join(' ')}`.toLowerCase().includes(keyword)
  })
  return TYPE_GROUP_DEFS.map((group) => ({
    id: group.id,
    label: t(group.labelKey /* i18n: 资源类型分组 */),
    items: matched.filter((item) => group.types.includes(item.value)),
  })).filter((group) => group.items.length > 0)
})
function iconFor(value: string): string {
  return TYPE_ICONS[value] ?? '📁'
}
function typeMeta(value: string): string {
  if (value === 'comic') return 'CBZ · CBR · CBT · CB7 · 7Z · ZIP'
  const profile = profileFor(value as ResourceType)
  return (profile?.extensions ?? [])
    .slice(0, 4)
    .map((ext) => ext.toUpperCase())
    .join(' · ')
}
function selectType(value: ResourceType): void {
  resourceType.value = value
}
function selectTypeAndContinue(value: ResourceType): void {
  selectType(value)
  goSource()
}
const editingDraft = ref<string | null>(null)
const editing = computed(
  () => !!editingDraft.value && editingDraft.value === preview.value?.draftId,
)
function adoptRevision(plan: ImportPreview) {
  preview.value = plan
  errorMessage.value = ''
  editingDraft.value = null
}
const reviewOpen = ref(false)
const aiTitle = ref(false)
const savingPolicy = ref(false)
async function onAiTitleChange(checked: boolean): Promise<void> {
  savingPolicy.value = true
  aiTitle.value = checked
  try {
    await saveImportSettings(checked)
    preview.value = null
  } catch {
    aiTitle.value = !checked
    notify.toast.error(t('failedToSaveTheAiCleanup' /* i18n: 保存 AI 清洗开关失败 */))
  } finally {
    savingPolicy.value = false
  }
}
onMounted(async () => {
  try {
    aiTitle.value = (await getImportSettings()).aiTitle
  } catch {
    aiTitle.value = false
  }
})
const percent = computed(() => {
  if (!job.value) return null
  // 后端按阶段折算（校验 30% / 复制 60% / 封面 10%），复制阶段按字节推进
  if (typeof job.value.percent === 'number' && job.value.percent > 0) {
    return Math.min(100, Math.round(job.value.percent))
  }
  if (job.value.total <= 0) return null
  return Math.min(100, Math.round((job.value.done / job.value.total) * 100))
})

/** 复制阶段的速率与剩余时间；没有就返回空串 */
const speedLabel = computed(() => {
  const current = job.value
  if (!current || current.phase !== 'copy') return ''
  const parts: string[] = []
  if (current.speedMbps && current.speedMbps > 0) {
    parts.push(`${current.speedMbps.toFixed(0)} MB/s`)
  }
  if (current.etaSeconds && current.etaSeconds > 0) {
    parts.push(
      t('aboutName1Left' /* i18n: 剩余约 {name1} */, {
        name1: formatEta(current.etaSeconds),
      }),
    )
  }
  return parts.join(' · ')
})
function formatEta(seconds: number): string {
  const minutes = Math.floor(seconds / 60)
  const rest = Math.round(seconds % 60)
  if (minutes <= 0)
    return t('name1Sec' /* i18n: {name1} 秒 */, {
      name1: rest,
    })
  if (minutes < 60)
    return t('name1MinName2Sec' /* i18n: {name1} 分 {name2} 秒 */, {
      name1: minutes,
      name2: rest,
    })
  return t('name1HrName2Min' /* i18n: {name1} 小时 {name2} 分 */, {
    name1: Math.floor(minutes / 60),
    name2: minutes % 60,
  })
}
const phaseLabel = computed(() => {
  if (job.value?.status === 'cancelled') return t('importCancelled' /* i18n: 导入已停止 */)
  if (errorMessage.value) return t('importFinished' /* i18n: 导入结束 */)
  if (!job.value)
    return busy.value
      ? t('preparing' /* i18n: 正在准备… */)
      : t('waitingForSelection' /* i18n: 等待选择 */)
  if (job.value.status === 'done' && job.value.skippedError)
    return t('importFinished' /* i18n: 导入结束 */)
  if (job.value.status === 'done') return t('importComplete' /* i18n: 导入完成 */)
  if (job.value.phase === 'copy') return t('copying' /* i18n: 正在复制… */)
  if (job.value.phase === 'probe') return t('computingMetadata' /* i18n: 正在计算元数据… */)
  if (job.value.phase === 'hash') return t('verifyingFiles' /* i18n: 正在校验文件… */)
  if (job.value.phase === 'cover') return t('generatingCovers' /* i18n: 正在生成封面… */)
  if (job.value.phase === 'thumb') return t('generatingThumbnails' /* i18n: 正在生成缩略图… */)
  if (job.value.phase === 'index') return t('addingToScrapeQueue' /* i18n: 正在加入抓取队列… */)
  return t('importing' /* i18n: 正在导入… */)
})
function onShow(show: boolean): void {
  if (!show) close()
}
defineExpose({
  open,
})
</script>

<style scoped lang="less">
.wizard-step {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-3);
}

.type-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--sm-space-3);
}
.type-head__hint {
  margin: 0;
}
.type-head__sub {
  margin: 2px 0 0;
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}
.type-head__search {
  flex: 0 0 200px;
  width: 200px;
}
.type-scroll {
  max-height: 340px;
  overflow-y: auto;
  padding-right: 2px;
}
.type-group + .type-group {
  margin-top: var(--sm-space-3);
}
.type-group__label {
  margin-bottom: 6px;
  font-size: var(--sm-font-xs);
  letter-spacing: 0.04em;
  color: var(--sm-color-text-muted);
}
.type-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}
.type-card {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  padding: 8px 10px;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-surface);
  color: var(--sm-color-text);
  text-align: left;
  cursor: pointer;
}
.type-card:hover {
  border-color: var(--sm-color-primary);
}
.type-card.is-active {
  border-color: var(--sm-color-primary);
  background: var(--sm-color-bg-page);
  box-shadow: inset 0 0 0 1px var(--sm-color-primary);
}
.type-card__icon {
  flex: none;
  font-size: var(--sm-font-lg);
  line-height: 1;
}
.type-card__text {
  display: flex;
  flex-direction: column;
  min-width: 0;
  gap: 1px;
}
.type-card__text strong {
  font-size: var(--sm-font-sm);
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.type-card__text small {
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.type-card__check {
  position: absolute;
  right: 6px;
  top: 4px;
  font-size: var(--sm-font-xs);
  color: var(--sm-color-primary);
}
.type-empty {
  margin: var(--sm-space-4) 0;
  text-align: center;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
@media (max-width: 640px) {
  .type-head {
    flex-direction: column;
  }
  .type-head__search {
    width: 100%;
    flex: none;
  }
  .type-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.wizard-source-error {
  white-space: pre-line;
  overflow-wrap: anywhere;
}

.wizard__actions {
  justify-content: flex-end;
  margin-top: 4px;
}

.details {
  margin: 0;
  padding-left: 1.2em;
  max-height: 180px;
  overflow: auto;
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
  overflow-wrap: anywhere;
  word-break: break-word;
}
</style>
