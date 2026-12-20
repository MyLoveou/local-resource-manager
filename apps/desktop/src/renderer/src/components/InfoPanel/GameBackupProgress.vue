<template>
  <div v-if="active || lastAuto" class="game-job">
    <template v-if="active">
      <div class="game-job__head">
        <span class="game-job__label"
          >{{ jobTitle(active) }} · {{ t(jobPhaseKey(active.phase)) }}</span
        >
        <NButton
          v-if="!active.cancelRequested"
          size="tiny"
          quaternary
          :loading="cancelling"
          @click="emit('cancel', active.id)"
        >
          {{ t('gameBackupCancel' /* i18n: 取消 */) }}
        </NButton>
        <span v-else class="game-job__muted">{{
          t('gameBackupCancelling' /* i18n: 正在取消… */)
        }}</span>
      </div>
      <TaskProgress
        v-if="percent !== null"
        type="line"
        :percentage="percent"
        processing
        :height="6"
        :show-indicator="false"
      />
      <p class="game-job__detail">
        {{
          t('gameBackupJobFilesBytes' /* i18n: 已处理 {files} 个文件 · {bytes} */, {
            files: `${active.processedFiles} / ${active.totalFiles}`,
            bytes: bytesText(active),
          })
        }}
      </p>
    </template>
    <p
      v-else-if="lastAuto"
      class="game-job__last"
      :class="{ 'game-job__last--failed': lastAuto.state === 'failed' }"
    >
      {{ autoText(lastAuto) }}
    </p>
  </div>
</template>

<script setup lang="ts">
import { NButton } from 'naive-ui'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import TaskProgress from '@/components/TaskProgress.vue'
import { formatLocaleDateTime } from '@/domain/datetime'
import { jobPhaseKey, jobProgressPercent } from '@/domain/gameBackupJobs'
import type { GameBackupJob } from '@/hooks/useGameSaves'

const props = defineProps<{
  active: GameBackupJob | null
  lastAuto?: GameBackupJob | null
  cancelling?: boolean
}>()
const emit = defineEmits<{ cancel: [jobId: string] }>()
const { t } = useI18n()

const percent = computed(() => (props.active ? jobProgressPercent(props.active) : null))

function jobTitle(job: GameBackupJob): string {
  if (job.kind === 'restore') return t('gameBackupJobRestore' /* i18n: 恢复存档 */)
  if (job.kind === 'auto') return t('gameBackupJobAuto' /* i18n: 自动备份 */)
  return t('gameBackupJobBackup' /* i18n: 备份存档 */)
}

function formatBytes(value: number): string {
  if (value >= 1024 * 1024) return `${(value / 1024 / 1024).toFixed(1)} MB`
  if (value >= 1024) return `${Math.round(value / 1024)} KB`
  return `${value} B`
}

function bytesText(job: GameBackupJob): string {
  return `${formatBytes(job.processedBytes)} / ${formatBytes(job.totalBytes)}`
}

function formatTime(value: string | null | undefined): string {
  if (!value) return ''
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : formatLocaleDateTime(date)
}

function autoText(job: GameBackupJob): string {
  if (job.state === 'failed') {
    return t('gameAutoBackupLastFailed' /* i18n: 最近自动备份失败：{reason} */, {
      reason: job.error ?? '',
    })
  }
  if (job.state === 'cancelled') {
    return t('gameAutoBackupLastCancelled' /* i18n: 最近自动备份已取消 */)
  }
  const time = formatTime(job.finishedAt ?? job.createdAt)
  if (job.error) {
    return t('gameAutoBackupLastSucceededWithWarning' /* i18n: 最近自动备份：成功，但{reason} */, {
      reason: job.error,
    })
  }
  return t('gameAutoBackupLastSucceeded' /* i18n: 最近自动备份：成功（{time}） */, { time })
}
</script>

<style scoped>
.game-job {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
  padding: var(--sm-space-1) var(--sm-space-2);
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-sm);
  font-size: var(--sm-font-xs);
}

.game-job__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sm-space-2);
}

.game-job__label {
  color: var(--sm-color-text);
  font-weight: 600;
}

.game-job__detail,
.game-job__last {
  margin: 0;
  color: var(--sm-color-text-muted);
  line-height: var(--sm-line-base);
  overflow-wrap: anywhere;
}

.game-job__last--failed {
  color: var(--sm-color-danger);
}

.game-job__muted {
  color: var(--sm-color-text-muted);
}
</style>
