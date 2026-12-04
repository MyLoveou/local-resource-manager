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

import ResourceBrowser from '@/components/ResourceBrowser/index.vue'
import { useSearchQuerySync } from '@/hooks/useSearchQuerySync'

const { q } = useSearchQuerySync()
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
