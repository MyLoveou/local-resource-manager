<template>
  <NAlert type="info" :bordered="false">
    <div class="game-hints">
      <div>
        {{ detection.evidence.join('；') || t('gameDetectNoEvidence' /* i18n: 没有识别证据 */) }}
      </div>
      <div v-if="detection.notes.length" class="game-hints__muted">
        {{ detection.notes.join('；') }}
      </div>

      <div v-if="saveSuggestions.length" class="game-hints__group">
        <div class="game-hints__label game-hints__label--row">
          <span>{{ t('gameDetectionSaveSuggestions' /* i18n: 存档目录建议 */) }}</span>
          <NButton
            v-if="saveSuggestions.length > 1"
            size="tiny"
            quaternary
            @click="emit('adopt-all-save-paths')"
          >
            {{ t('gameAdoptAllSavePaths' /* i18n: 全部添加 */) }}
          </NButton>
        </div>
        <div v-for="item in saveSuggestions" :key="item.path" class="game-hints__item">
          <div class="game-hints__value">
            <span class="game-hints__path" :title="item.path">{{ item.path }}</span>
            <NTag size="tiny" :bordered="false" :type="item.exists ? 'success' : 'warning'">
              {{
                item.exists
                  ? t('gameSavePathExists' /* i18n: 存在 */)
                  : t('gameSavePathMissing' /* i18n: 未找到 */)
              }}
            </NTag>
          </div>
          <NButton size="tiny" @click="emit('adopt-save-path', item.path)">
            {{ t('gameAdoptSuggestion' /* i18n: 采用 */) }}
          </NButton>
        </div>
      </div>

      <div v-if="workingDirectorySuggestion" class="game-hints__group">
        <div class="game-hints__label">
          {{ t('gameDetectionWorkingDirectory' /* i18n: 工作目录建议 */) }}
        </div>
        <div class="game-hints__item">
          <span class="game-hints__path" :title="workingDirectorySuggestion">
            {{ workingDirectorySuggestion }}
          </span>
          <NButton size="tiny" @click="emit('adopt-working-directory', workingDirectorySuggestion)">
            {{ t('gameAdoptSuggestion' /* i18n: 采用 */) }}
          </NButton>
        </div>
      </div>

      <div v-if="launchSuggestions.length" class="game-hints__group">
        <div class="game-hints__label game-hints__label--row">
          <span>{{ t('gameDetectionLaunchCandidates' /* i18n: 启动项建议 */) }}</span>
          <NButton
            v-if="launchSuggestions.length > 1"
            size="tiny"
            quaternary
            @click="emit('adopt-all-launches')"
          >
            {{ t('gameAdoptAllLaunches' /* i18n: 全部采用 */) }}
          </NButton>
        </div>
        <div v-for="item in launchSuggestions" :key="item.path" class="game-hints__item">
          <div class="game-hints__value">
            <span class="game-hints__path" :title="item.path">{{ item.path }}</span>
            <span v-if="item.label" class="game-hints__muted">{{ item.label }}</span>
          </div>
          <NButton size="tiny" @click="emit('adopt-launch', item)">
            {{ t('gameAdoptLaunch' /* i18n: 采用为启动项 */) }}
          </NButton>
        </div>
      </div>
    </div>
  </NAlert>
</template>

<script setup lang="ts">
/**
 * 检测结果与建议：证据/notes 只读展示，存档目录、工作目录、启动项候选逐条「采用」，
 * 不直接改写父级草稿；是否可展示（已添加/已采用的不显示）由父级计算后传入。
 */
import { NAlert, NButton, NTag } from 'naive-ui'
import { useI18n } from 'vue-i18n'

import type { GameDetection, GameLaunch } from '@/hooks/useGameSaves'

defineProps<{
  detection: GameDetection
  saveSuggestions: GameDetection['savePaths']
  workingDirectorySuggestion: string
  launchSuggestions: GameLaunch[]
}>()

const emit = defineEmits<{
  'adopt-save-path': [path: string]
  'adopt-working-directory': [path: string]
  'adopt-launch': [candidate: GameLaunch]
  'adopt-all-save-paths': []
  'adopt-all-launches': []
}>()
const { t } = useI18n()
</script>

<style scoped>
.game-hints {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
  font-size: var(--sm-font-xs);
  line-height: var(--sm-line-base);
}

.game-hints__muted {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}

.game-hints__group {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
  padding-top: var(--sm-space-1);
  border-top: 1px solid var(--sm-color-border);
}

.game-hints__label {
  font-weight: 600;
  color: var(--sm-color-text);
}

.game-hints__label--row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sm-space-1);
}

.game-hints__item {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--sm-space-1);
  min-width: 0;
}

.game-hints__value {
  display: flex;
  flex: 1;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sm-space-1);
  min-width: 0;
}

.game-hints__path {
  min-width: 0;
  color: var(--sm-color-text);
  overflow-wrap: anywhere;
  word-break: break-word;
}

.game-hints__item > .n-button {
  flex-shrink: 0;
}
</style>
