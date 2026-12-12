<script setup lang="ts">
import { computed } from 'vue'
import { t } from '@/i18n'
import { formatLocaleDateTime, formatLocaleTime } from '@/domain/datetime'
import { formatDuration } from '@/domain/format'
import { useGameStats } from '@/hooks/useGameStats'

const props = defineProps<{ resourceId: number }>()
const { stats, stopping, starting, currentSeconds, start, stop } = useGameStats(props.resourceId)

const totalText = computed(
  () =>
    formatDuration(
      (stats.value?.totalSeconds ?? 0) + (stats.value?.active ? currentSeconds.value : 0),
    ) ?? '0:00',
)
const currentText = computed(() => formatDuration(currentSeconds.value) ?? '0:00')
const lastText = computed(() => {
  if (!stats.value?.lastPlayedAt) return t('gameNoSessions' /* i18n: 还没有游玩记录 */)
  return formatLocaleDateTime(stats.value.lastPlayedAt)
})
const lastEndedText = computed(() =>
  stats.value?.lastEndedAt ? formatLocaleDateTime(stats.value.lastEndedAt) : '—',
)
const recent = computed(() => stats.value?.sessions.slice(0, 5) ?? [])
function sessionRange(startedAt: string, endedAt: string | null): string {
  const start = formatLocaleDateTime(startedAt)
  return endedAt
    ? `${start} → ${formatLocaleTime(endedAt)}`
    : `${start} → ${t('gamePlayingNow' /* i18n: 进行中 */)}`
}
</script>

<template>
  <div v-if="stats" class="game-stats">
    <div class="game-stats__head">
      <span class="game-stats__label">{{ t('gameTotalTime' /* i18n: 总时长 */) }}</span>
      <span class="game-stats__value">{{ totalText }}</span>
    </div>
    <div class="game-stats__current">
      <span>{{ t('gameCurrentSession' /* i18n: 本次游玩 */) }}</span>
      <strong>{{ currentText }}</strong>
      <span v-if="stats.active" class="game-stats__live">{{
        t('gamePlayingNow' /* i18n: 进行中 */)
      }}</span>
    </div>
    <div class="game-stats__row">
      <span>{{ t('gameSessionCount' /* i18n: 游玩次数 */) }} {{ stats.sessionCount }}</span>
    </div>
    <div class="game-stats__row">
      <span>{{ t('gameLastPlayed' /* i18n: 最近游玩 */) }} {{ lastText }}</span>
    </div>
    <div class="game-stats__row">
      <span>{{ t('gameLastEnded' /* i18n: 最近结束 */) }} {{ lastEndedText }}</span>
    </div>
    <div class="game-stats__actions">
      <n-button v-if="stats.active" size="tiny" :loading="stopping" @click="stop">
        {{ t('gameStopSession' /* i18n: 结束本次游玩 */) }}
      </n-button>
      <n-button v-else size="tiny" :loading="starting" @click="start">
        {{ t('gameStartSession' /* i18n: 开始本次游玩 */) }}
      </n-button>
    </div>
    <details v-if="recent.length" class="game-stats__history">
      <summary>{{ t('gameSessionHistory' /* i18n: 最近记录 */) }}</summary>
      <ul>
        <li v-for="item in recent" :key="item.id">
          <span>{{ sessionRange(item.startedAt, item.endedAt) }}</span>
          <strong>{{ formatDuration(item.durationSeconds || item.currentSeconds) }}</strong>
        </li>
      </ul>
    </details>
  </div>
</template>

<style scoped>
.game-stats {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin: 6px 0;
  padding: 8px;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-muted);
  font-size: var(--sm-font-sm);
}
.game-stats__head,
.game-stats__current {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}
.game-stats__label {
  color: var(--sm-color-text-muted);
}
.game-stats__value {
  font-size: var(--sm-font-lg);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}
.game-stats__current strong {
  font-variant-numeric: tabular-nums;
}
.game-stats__row {
  display: flex;
  gap: 8px;
  color: var(--sm-color-text-muted);
}
.game-stats__live {
  color: var(--sm-color-success);
}
.game-stats__actions {
  display: flex;
  gap: 8px;
}
.game-stats__history {
  margin-top: 4px;
  color: var(--sm-color-text-muted);
}
.game-stats__history ul {
  margin: 6px 0 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.game-stats__history li {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}
</style>
