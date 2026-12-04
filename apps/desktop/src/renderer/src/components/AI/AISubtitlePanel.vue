<template>
  <section class="sm-panel">
    <div class="sm-panel__head">
      <h3 class="sm-panel__title">{{ t('subtitleSearch' /* i18n: 字幕搜索 */) }}</h3>
    </div>
    <div class="sm-actions">
      <n-input
        v-model:value="query"
        class="subtitle-query"
        :maxlength="100"
        clearable
        :placeholder="t('subtitleSearchPlaceholder' /* i18n: 搜索字幕中的文字 */)"
        @keydown.enter.prevent="search"
      />
      <n-button :disabled="busy || !query.trim()" @click="search">
        {{ t('search' /* i18n: 搜索 */) }}
      </n-button>
      <n-button :disabled="busy" @click="rebuild">
        {{ t('updateSubtitleIndex' /* i18n: 更新字幕索引 */) }}
      </n-button>
    </div>
    <TaskProgress v-if="job && busy" :percentage="job.percent" processing />
    <p v-if="error" class="sm-error-text" role="alert">{{ error }}</p>
    <p v-else-if="job?.message" class="sm-hint" role="status">{{ job.message }}</p>
    <div v-if="results?.length === 0" class="sm-empty">
      {{ t('noSubtitleMatches' /* i18n: 没有找到匹配字幕 */) }}
    </div>
    <ul v-if="results?.length" class="ai-subtitle-list">
      <li v-for="hit in results" :key="`${hit.trackId}:${hit.ordinal}`">
        <button type="button" class="ai-subtitle-hit" @click="play(hit)">
          <strong class="ai-subtitle-hit__title">
            {{ hit.title }} · {{ timestamp(hit.startMs) }}
          </strong>
          <small v-if="hit.trackTitle" class="sm-hint">{{ hit.trackTitle }}</small>
          <span class="sm-hint">{{ hit.excerpt }}</span>
        </button>
      </li>
    </ul>
  </section>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { NButton, NInput } from 'naive-ui'
import TaskProgress from '@/components/TaskProgress.vue'
import { useSubtitleSearch } from '@/hooks/useSubtitleSearch'

const { t } = useI18n()
const { job, query, results, error, busy, search, rebuild, play } = useSubtitleSearch()

function timestamp(ms: number): string {
  const seconds = Math.floor(ms / 1000)
  const fields = [Math.floor(seconds / 3600), Math.floor((seconds % 3600) / 60), seconds % 60]
  return fields.map((value) => String(value).padStart(2, '0')).join(':')
}
</script>

<style scoped>
.subtitle-query {
  flex: 1;
  min-width: 0;
}

.ai-subtitle-list {
  padding: 0;
  margin: 0;
  list-style: none;
}

.ai-subtitle-hit {
  display: grid;
  gap: var(--sm-space-1);
  width: 100%;
  padding: var(--sm-space-3) var(--sm-space-2);
  border: 0;
  border-bottom: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  background: transparent;
  color: inherit;
  text-align: left;
  cursor: pointer;
}

.ai-subtitle-hit:hover {
  background: var(--sm-color-bg-muted);
}

.ai-subtitle-hit__title {
  font-size: var(--sm-font-base);
  font-weight: 600;
}
</style>
