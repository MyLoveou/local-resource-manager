<template>
  <section class="subtitle-panel">
    <div class="subtitle-actions">
      <n-input
        v-model:value="query"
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
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-else-if="job?.message" role="status">{{ job.message }}</p>
    <p v-if="results?.length === 0">
      {{ t('noSubtitleMatches' /* i18n: 没有找到匹配字幕 */) }}
    </p>
    <ul v-if="results?.length">
      <li v-for="hit in results" :key="`${hit.trackId}:${hit.ordinal}`">
        <button type="button" class="subtitle-hit" @click="play(hit)">
          <strong>{{ hit.title }} · {{ timestamp(hit.startMs) }}</strong>
          <small v-if="hit.trackTitle">{{ hit.trackTitle }}</small>
          <span>{{ hit.excerpt }}</span>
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
.subtitle-panel {
  display: grid;
  gap: 12px;
}
.subtitle-actions {
  display: flex;
  gap: 8px;
}
.subtitle-panel ul {
  list-style: none;
  padding: 0;
  margin: 0;
}
.subtitle-hit {
  display: grid;
  width: 100%;
  gap: 4px;
  padding: 9px;
  text-align: left;
  cursor: pointer;
  border: 0;
  border-bottom: 1px solid var(--sm-color-border);
  background: transparent;
  color: inherit;
}
.subtitle-hit:hover {
  background: var(--sm-color-bg-muted);
}
</style>
