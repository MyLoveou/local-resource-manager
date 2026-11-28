<template>
  <div class="search-page">
    <p v-if="!q" class="search-page__hint">
      {{ t('1eec9126b90e470d') }}
    </p>
    <ResourceBrowser v-else :empty-hint="t('cee48c114ce29e65')" />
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
const q = computed(() => String(route.query.q ?? '').trim())

watch(
  q,
  (value) => {
    if (value) browse.patch(undefined, undefined, { q: value })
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
