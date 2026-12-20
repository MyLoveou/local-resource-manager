<template>
  <section class="sm-panel">
    <div class="sm-panel__head">
      <h3 class="sm-panel__title">
        {{ ai.job ? jobTitle(ai.job.kind) : t('aiTasks' /* i18n: AI 任务 */) }}
      </h3>
      <n-tag v-if="ai.job" size="small" :bordered="false" :type="jobTagType(ai.job.status)">
        {{ jobStatusText(ai.job.status) }}
      </n-tag>
    </div>
    <template v-if="ai.job">
      <TaskProgress
        v-if="ai.job.status === 'queued' || ai.job.status === 'running'"
        type="line"
        :percentage="jobPercent"
        processing
        :height="6"
      />
      <p class="sm-hint">
        {{ ai.job.message || jobProgressText }}
      </p>
      <p v-if="ai.job.failed" class="sm-hint">
        {{ t('failed' /* i18n: 失败 */) }}
        {{ t('imageCount' /* i18n: {count} 张 */, { count: ai.job.failed }) }}
      </p>
      <p v-if="ai.job.status === 'error'" class="sm-error-text" role="alert">
        {{ ai.job.message }}
      </p>
    </template>
    <p v-else class="sm-hint">
      {{
        t(
          'afterInstallingModelsBuildingAnIndex' /* i18n: 安装模型、建立索引或分析文案后，任务进度会显示在这里。 */,
        )
      }}
    </p>
  </section>

  <section class="sm-panel">
    <div class="sm-panel__head">
      <h3 class="sm-panel__title">{{ t('taskHistory' /* i18n: 任务历史 */) }}</h3>
      <n-tag size="small" :bordered="false">{{ ai.jobHistory.length }}</n-tag>
    </div>
    <div v-if="ai.jobHistory.length" class="ai-job-list">
      <div v-for="item in ai.jobHistory" :key="item.id" class="ai-job-row">
        <div class="ai-job-row__main">
          <strong class="ai-job-row__title">{{ jobTitle(item.kind) }}</strong>
          <p class="sm-hint">
            {{ formatJobTime(item.createdAt) }} ·
            {{ item.message || t('noDetails' /* i18n: 无详情 */) }}
          </p>
        </div>
        <span v-if="item.failed" class="sm-error-text">
          {{ t('failed' /* i18n: 失败 */) }} {{ item.failed }}
        </span>
        <n-tag size="small" :bordered="false" :type="jobTagType(item.status)">
          {{ jobStatusText(item.status) }}
        </n-tag>
      </div>
    </div>
    <div v-else class="sm-empty">
      {{ t('noAiOperationHistoryYet' /* i18n: 还没有 AI 操作历史。 */) }}
    </div>
  </section>
</template>

<script setup lang="ts">
import TaskProgress from '@/components/TaskProgress.vue'
/** AI 中心的任务 tab：当前任务 + 历史。 */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { NTag } from 'naive-ui'
import { useAIStore } from '@/application/stores/ai'
import { formatLocaleDateTime } from '@/domain/datetime'

const { t } = useI18n()
const ai = useAIStore()

const jobPercent = computed(() => ai.job?.percent ?? null)
const jobProgressText = computed(() => {
  const job = ai.job
  if (!job) return ''
  if (job.total > 0) return `${job.done}/${job.total}`
  return job.message || ''
})

function jobStatusText(status: string): string {
  switch (status) {
    case 'queued':
      return t('queued' /* i18n: 排队中 */)
    case 'running':
      return t('inProgress' /* i18n: 进行中 */)
    case 'done':
      return t('completed' /* i18n: 已完成 */)
    case 'error':
      return t('failed' /* i18n: 失败 */)
    default:
      return status
  }
}

function jobTagType(status: string): 'default' | 'info' | 'success' | 'warning' | 'error' {
  switch (status) {
    case 'running':
      return 'info'
    case 'done':
      return 'success'
    case 'error':
      return 'error'
    case 'queued':
      return 'warning'
    default:
      return 'default'
  }
}

function jobTitle(kind: string): string {
  if (kind === 'install') return t('downloadModel' /* i18n: 下载模型 */)
  if (kind === 'index') return t('buildIndex' /* i18n: 建立索引 */)
  if (kind === 'caption') return t('analyzeImageCaptions' /* i18n: 分析图片文案 */)
  if (kind === 'ocr') return t('imageTextRecognition' /* i18n: OCR 文字识别 */)
  if (kind === 'vector') return t('imageVisualIndex' /* i18n: 视觉索引 */)
  if (kind === 'tags') return t('imageTagSuggestions' /* i18n: 标签建议 */)
  if (kind === 'vlm-pull') return t('downloadVlmModel' /* i18n: 下载 VLM 模型 */)
  return t('aiTasks' /* i18n: AI 任务 */)
}

function formatJobTime(value: string): string {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : formatLocaleDateTime(date)
}
</script>

<style scoped>
.ai-job-list {
  display: grid;
  gap: var(--sm-space-2);
}

.ai-job-row {
  display: flex;
  align-items: center;
  gap: var(--sm-space-3);
  padding-bottom: var(--sm-space-2);
  border-bottom: 1px solid var(--sm-color-border);
}

.ai-job-row:last-child {
  padding-bottom: 0;
  border-bottom: 0;
}

.ai-job-row__main {
  flex: 1;
  min-width: 0;
}

.ai-job-row__title {
  font-size: var(--sm-font-base);
  font-weight: 600;
  overflow-wrap: anywhere;
}
</style>
