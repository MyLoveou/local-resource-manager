<template>
  <details @toggle="onToggle">
    <summary>{{ t('importIgnoreRules' /* i18n: 导入忽略规则 */) }}</summary>
    <fieldset :disabled="busy || !ready">
      <label
        >{{ t('ignoreFilePatterns' /* i18n: 文件名或目录名规则（逗号分隔，支持 *） */) }}
        <input v-model="patterns" placeholder="sample, *-sample.*"
      /></label>
      <label
        >{{ t('minimumImportBytes' /* i18n: 最小文件大小（字节） */) }}
        <input v-model.number="bytes" type="number" min="0"
      /></label>
      <button type="button" @click="save">{{ t('save' /* i18n: 保存 */) }}</button>
    </fieldset>
    <p v-if="error" role="alert">{{ error }}</p>
  </details>
</template>
<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { useImportRules } from '@/hooks/useImportRules'
const { t } = useI18n()
const emit = defineEmits<{ saved: [] }>()
const { patterns, bytes, error, busy, ready, sync } = useImportRules()
function onToggle(event: Event) {
  if ((event.target as HTMLDetailsElement).open && !ready.value) void sync()
}
async function save() {
  await sync(true)
  if (!error.value) emit('saved')
}
</script>
<style scoped>
fieldset,
label {
  display: grid;
  gap: 0.4rem;
}
</style>
