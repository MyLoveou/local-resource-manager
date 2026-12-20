<template>
  <n-modal v-model:show="show" class="sm-dialog--sm" preset="card" :title="title">
    <p class="entity-detail-merge__hint">{{ hint }}</p>
    <n-select v-model:value="sourceId" filterable :placeholder="placeholder" :options="options" />
    <template #footer>
      <div class="entity-detail-merge__actions">
        <n-button @click="show = false">{{ t('cancel' /* i18n: 取消 */) }}</n-button>
        <n-button type="primary" :disabled="sourceId === null" @click="emit('confirm')">
          {{ t('merge' /* i18n: 合并 */) }}
        </n-button>
      </div>
    </template>
  </n-modal>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { NButton, NModal, NSelect } from 'naive-ui'

defineProps<{
  title: string
  hint: string
  placeholder: string
  options: { label: string; value: number }[]
}>()

const show = defineModel<boolean>('show', { required: true })
const sourceId = defineModel<number | null>('sourceId', { required: true })
const emit = defineEmits<{ confirm: [] }>()
</script>

<style scoped lang="less">
.entity-detail-merge__hint {
  color: var(--sm-color-text-muted);
  font-size: 12px;
  line-height: 1.6;
}

.entity-detail-merge__actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
</style>
