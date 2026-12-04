<template>
  <div class="search-page">
    <p v-if="!q" class="search-page__hint">
      {{ t('enterKeywordsToSearchTheWhole' /* i18n: 输入关键词搜索全库 */) }}
    </p>
    <ResourceBrowser v-else :empty-hint="t('noMatches' /* i18n: 无匹配 */)" />
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import ResourceBrowser from '@/components/ResourceBrowser/index.vue'
import { useBrowseQueryStore } from '@/application/stores/browseQuery'

const route = useRoute()
const browse = useBrowseQueryStore()
// 搜索词唯一真源在 store；页面只做 route → store 的单向恢复
const q = computed(() => browse.q.trim())

watch(
  () => route.query.q,
  (value) => {
    const next = String(value ?? '')
    if (next !== browse.q) browse.setQuery(next)
  },
  { immediate: true },
)
</script>

<style scoped lang="less">
.search-page {
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.search-page__hint {
  padding: var(--sm-space-3);
  color: var(--sm-color-text-muted);
}
</style>
