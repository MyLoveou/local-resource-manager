<template>
  <div class="search-page">
    <div class="search-page__bar">
      <n-input
        v-model:value="draft"
        clearable
        :placeholder="t('search' /* i18n: 搜索 */)"
        @keyup.enter="apply"
      />
      <n-button type="primary" @click="apply">{{ t('search' /* i18n: 搜索 */) }}</n-button>
    </div>
    <p v-if="q" class="search-page__summary">
      {{ t('searchResultsFor' /* i18n: 搜索：{query} */, { query: q }) }}
    </p>
    <p v-else class="search-page__hint">
      {{ t('enterKeywordsToSearchTheWhole' /* i18n: 输入关键词搜索全库 */) }}
    </p>
    <ResourceBrowser
      v-if="q"
      class="search-page__results"
      :empty-hint="t('noMatches' /* i18n: 无匹配 */)"
      hide-controls
    />
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NInput } from 'naive-ui'
import { t } from '@/i18n'
import ResourceBrowser from '@/components/ResourceBrowser/index.vue'
import { useSearchQuerySync } from '@/hooks/useSearchQuerySync'

const router = useRouter()
const { q, setQuery } = useSearchQuerySync()
const draft = ref(q.value)

watch(q, (value) => {
  draft.value = value
})

function apply(): void {
  const next = draft.value.trim()
  setQuery(next)
  void router.replace({ query: next ? { q: next } : {} })
}
</script>

<style scoped>
.search-page {
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
}

.search-page__bar {
  display: flex;
  gap: var(--sm-space-2);
  padding: var(--sm-space-3);
  padding-bottom: 0;
}

.search-page__summary,
.search-page__hint {
  margin: 0;
  padding: 0 var(--sm-space-3);
  color: var(--sm-color-text-muted);
}

.search-page__results {
  min-height: 0;
  flex: 1;
}
</style>
