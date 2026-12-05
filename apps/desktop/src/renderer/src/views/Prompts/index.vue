<template>
  <section class="prompt-workbench">
    <n-tabs v-model:value="tab" type="bar" class="prompt-switch">
      <n-tab name="saves">{{ t('myPromptShelf' /* i18n: 我的提示词 */) }}</n-tab>
      <n-tab name="compose">{{ t('promptTagComposer' /* i18n: 图像标签编排 */) }}</n-tab>
    </n-tabs>
    <SavedPrompts v-if="tab === 'saves'" />
    <keep-alive><Composer v-if="tab === 'compose'" /></keep-alive>
  </section>
</template>
<script setup lang="ts">
import { defineAsyncComponent, ref } from 'vue'
import { NTabs, NTab } from 'naive-ui'
import { useI18n } from 'vue-i18n'
import SavedPrompts from './SavedPrompts.vue'
const Composer = defineAsyncComponent(() => import('./Composer.vue'))
const { t } = useI18n()
const tab = ref('saves')
</script>
<style scoped>
.prompt-workbench {
  height: 100%;
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.prompt-switch {
  padding-inline: var(--sm-space-6);
  box-sizing: border-box;
  flex: none;
}
.prompt-workbench > :last-child {
  min-height: 0;
  flex: 1;
}
</style>
