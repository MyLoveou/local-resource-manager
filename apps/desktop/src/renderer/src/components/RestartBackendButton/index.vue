<template>
  <div class="restart-backend">
    <n-button size="small" :loading="restarting" @click="run">
      {{ t('d59fbb1eb997485e') }}
    </n-button>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { ref } from 'vue'
import { NButton } from 'naive-ui'
import { notify } from '@/application/notify'
const restarting = ref(false)
async function run(): Promise<void> {
  restarting.value = true
  try {
    const result = await window.electron.restartBackend()
    notify.toast.success(result.changed ? t('fbf38248b3d84750') : t('324eaddc3f5b83ec'))
  } catch {
    notify.toast.error(t('081ef53c92e13258'))
  } finally {
    restarting.value = false
  }
}
</script>

<style scoped lang="less"></style>
