<template>
  <section class="sm-panel">
    <div class="sm-panel__head">
      <h3 class="sm-panel__title">{{ t('indexVersions' /* i18n: 索引版本 */) }}</h3>
      <n-button size="small" :disabled="busy" @click="load">
        {{ t('refresh' /* i18n: 刷新 */) }}
      </n-button>
    </div>
    <p v-if="error" class="sm-error-text" role="alert">{{ error }}</p>
    <div v-if="!versions.length" class="sm-empty">
      {{ t('noIndexVersions' /* i18n: 尚无全量索引快照 */) }}
    </div>
    <ul v-else class="ai-version-list">
      <li v-for="version in versions" :key="version.id" class="ai-version-row">
        <span class="sm-hint">{{ version.publishedAt }}</span>
        <n-tag v-if="version.active" size="small" :bordered="false">
          {{ t('activeIndexVersion' /* i18n: 当前版本 */) }}
        </n-tag>
        <n-button
          v-else-if="version.restorable"
          size="tiny"
          :disabled="busy"
          @click="restore(version.id)"
        >
          {{ t('restoreIndexVersion' /* i18n: 切换到此版本 */) }}
        </n-button>
      </li>
    </ul>
  </section>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { NButton, NTag } from 'naive-ui'
import { useIndexVersions } from '@/hooks/useIndexVersions'
const { t } = useI18n()
const { versions, error, busy, load, restore } = useIndexVersions()
</script>

<style scoped>
.ai-version-list {
  display: grid;
  gap: var(--sm-space-2);
  padding: 0;
  margin: 0;
  list-style: none;
}

.ai-version-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sm-space-3);
  padding-bottom: var(--sm-space-2);
  border-bottom: 1px solid var(--sm-color-border);
}

.ai-version-row:last-child {
  padding-bottom: 0;
  border-bottom: 0;
}
</style>
