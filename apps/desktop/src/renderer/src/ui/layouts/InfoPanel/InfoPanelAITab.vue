<template>
  <section class="info-panel-section info-panel-ai-empty">
    <div class="info-panel-section-title">AI</div>
    <p>{{ t('c1b20d6652114b2d') }}</p>
    <div class="info-panel-ai-actions">
      <n-button v-if="isImage" size="small" @click="emit('similar')">
        {{ t('01ea7b36f2f995bc') }}
      </n-button>
      <n-button size="small" @click="emit('open-ai')">
        {{ t('21736fd1d0e5bf3b') }}
      </n-button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { NButton } from 'naive-ui'

defineProps<{ isImage: boolean }>()
const emit = defineEmits<{ similar: []; 'open-ai': [] }>()
</script>

<style scoped lang="less">
.info-panel-section {
  padding: 12px 0;
}

.info-panel-section-title {
  color: var(--sm-color-text);
  font-size: 12px;
  font-weight: 600;
}

.info-panel-ai-empty p {
  margin: 8px 0 12px;
  color: var(--sm-color-text-muted);
  font-size: 12px;
  line-height: 1.7;
}

.info-panel-ai-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
</style>
