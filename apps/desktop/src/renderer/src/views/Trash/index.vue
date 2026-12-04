<template>
  <div class="trash-page">
    <ResourceBrowser status="trashed" :empty-hint="t('trashIsEmpty' /* i18n: 回收站是空的 */)" />
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import ResourceBrowser from '@/components/ResourceBrowser/index.vue'
</script>

<style scoped lang="less">
.trash-page {
  height: 100%;
  min-height: 0;
}
</style>
