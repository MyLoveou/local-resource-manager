<template>
  <section class="ai-panel">
    <div class="ai-panel__row">
      <strong>{{ ai.job ? jobTitle(ai.job.kind) : t('f1a9267c9fb4a97e') }}</strong>
      <n-tag v-if="ai.job" size="small" :bordered="false" :type="jobTagType(ai.job.status)">
        {{ jobStatusText(ai.job.status) }}
      </n-tag>
    </div>
    <template v-if="ai.job">
      <n-progress
        v-if="ai.job.status === 'queued' || ai.job.status === 'running'"
        type="line"
        :percentage="jobPercent"
        :height="6"
      />
      <p class="ai-muted">
        {{ ai.job.message || jobProgressText }}
      </p>
      <p v-if="ai.job.failed" class="ai-muted">
        {{ t('d7aa3780c3580f58') }} {{ ai.job.failed }} 张
      </p>
      <p v-if="ai.job.status === 'error'" class="ai-center__error">
        {{ ai.job.message }}
      </p>
    </template>
    <p v-else class="ai-muted">{{ t('c5ac146322c10fec') }}</p>

    <div class="ai-panel__divider" />
    <div class="ai-panel__row">
      <strong>{{ t('9844ab4c2a2121c8') }}</strong>
      <n-tag size="small" :bordered="false">{{ ai.jobHistory.length }}</n-tag>
    </div>
    <div v-if="ai.jobHistory.length" class="ai-job-list">
      <div v-for="item in ai.jobHistory" :key="item.id" class="ai-job-row">
        <div class="ai-job-row__main">
          <strong>{{ jobTitle(item.kind) }}</strong>
          <p class="ai-muted">
            {{ formatJobTime(item.createdAt) }} · {{ item.message || t('1bfdc37ad4e2c7f5') }}
          </p>
        </div>
        <span v-if="item.failed" class="ai-job-row__failed">
          {{ t('d7aa3780c3580f58') }} {{ item.failed }}
        </span>
        <n-tag size="small" :bordered="false" :type="jobTagType(item.status)">
          {{ jobStatusText(item.status) }}
        </n-tag>
      </div>
    </div>
    <p v-else class="ai-muted">{{ t('da92c1c90f94490c') }}</p>
  </section>
</template>

<script setup lang="ts">
/** AI 中心的任务 tab：当前任务 + 历史。 */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { NProgress, NTag } from 'naive-ui'
import { useAIStore } from '@/application/stores/ai'

const { t } = useI18n()
const ai = useAIStore()

const jobPercent = computed(() => ai.job?.percent ?? 0)
const jobProgressText = computed(() => {
  const job = ai.job
  if (!job) return ''
  if (job.total > 0) return `${job.done}/${job.total}`
  return job.message || ''
})

function jobStatusText(status: string): string {
  switch (status) {
    case 'queued':
      return t('ff7fdeb2f6cf9daf')
    case 'running':
      return t('c690168931d0f11e')
    case 'done':
      return t('2cc35b6e41d70977')
    case 'error':
      return t('d7aa3780c3580f58')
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
  if (kind === 'install') return t('87adfd728271c9ba')
  if (kind === 'index') return t('694bb6436db85ce8')
  if (kind === 'caption') return t('fd86df244aa73143')
  if (kind === 'vlm-pull') return t('e7fde4a533898e3a')
  return t('f1a9267c9fb4a97e')
}

function formatJobTime(value: string): string {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString()
}
</script>
