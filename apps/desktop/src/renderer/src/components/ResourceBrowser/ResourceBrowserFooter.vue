<template>
  <span v-if="loadingMore">{{ t('loading' /* i18n: 加载中… */) }}</span>
  <button v-else-if="error" type="button" class="resource-browser__retry" @click="$emit('retry')">
    {{ t('failedToLoadClickToRetry' /* i18n: 加载失败，点击重试 */) }}
  </button>
  <span v-else-if="!hasMore && total > 0">
    {{ t('allLoaded' /* i18n: 已加载全部 */) }}
    {{ t('itemCount' /* i18n: {count} 项 */, { count: total }) }}
  </span>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'

const { t } = useI18n()

defineProps<{
  loadingMore: boolean
  error: boolean
  hasMore: boolean
  total: number
}>()

defineEmits<{
  retry: []
}>()
</script>
