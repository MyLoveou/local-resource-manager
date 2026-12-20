<script setup lang="ts">
/** 自定义分章：多级正则、预览与应用。 */
import { NButton, NInput } from 'naive-ui'
import { t } from '@/i18n'

const rulesText = defineModel<string>('rulesText', { required: true })

defineProps<{ preview: { count: number; titles: string[] } | null }>()

const emit = defineEmits<{ preview: []; apply: [] }>()
</script>

<template>
  <div class="parse-rules">
    <p class="sm-hint">{{ t('parseRulesHint' /* i18n: 每行一个正则，匹配章节标题。 */) }}</p>
    <n-input
      v-model:value="rulesText"
      type="textarea"
      :autosize="{ minRows: 4, maxRows: 8 }"
      placeholder="^Chapter\\s+[0-9]+.*"
    />
    <div class="parse-rules__actions">
      <span v-if="preview" class="sm-hint">
        {{ t('parseRulePreview' /* i18n: 预览：{count} 章 */, { count: preview.count }) }}
      </span>
      <n-button size="small" @click="emit('preview')">{{ t('preview' /* i18n: 预览 */) }}</n-button>
      <n-button size="small" type="primary" @click="emit('apply')">
        {{ t('apply' /* i18n: 应用 */) }}
      </n-button>
    </div>
    <ol v-if="preview" class="parse-rules__titles">
      <li v-for="title in preview.titles" :key="title">{{ title }}</li>
    </ol>
  </div>
</template>

<style scoped>
.parse-rules {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.parse-rules__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}
.parse-rules__titles {
  margin: 0;
  padding-left: 20px;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
</style>
