<template>
  <div class="assistant-settings">
    <p class="assistant-settings__hint">
      {{
        t(
          'assistantSettingsHint' /* i18n: 填 Ollama 或 OpenAI 兼容服务的地址与模型；未连接时助手会给出内置说明。 */,
        )
      }}
    </p>
    <label class="assistant-settings__field">
      <span>{{ t('provider' /* i18n: 服务类型 */) }}</span>
      <n-select
        v-model:value="form.provider"
        :options="providerOptions"
        :disabled="busy"
        size="small"
      />
    </label>
    <label class="assistant-settings__field">
      <span>{{ t('baseUrl' /* i18n: 服务地址 */) }}</span>
      <n-input
        v-model:value="form.baseUrl"
        size="small"
        placeholder="http://127.0.0.1:11434"
        :disabled="busy"
      />
    </label>
    <label class="assistant-settings__field">
      <span>{{ t('modelName' /* i18n: 模型 */) }}</span>
      <n-input
        v-model:value="form.model"
        size="small"
        placeholder="qwen2.5vl:3b"
        :disabled="busy"
      />
    </label>
    <label class="assistant-settings__field">
      <span>{{ t('apiKey' /* i18n: API Key */) }}</span>
      <n-input
        v-model:value="form.apiKey"
        type="password"
        show-password-on="click"
        size="small"
        :disabled="busy"
      />
    </label>
    <n-button size="small" type="primary" :loading="busy" @click="save">
      {{ t('save' /* i18n: 保存 */) }}
    </n-button>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NSelect } from 'naive-ui'
import { useAssistantSettings } from '@/hooks/useAssistant'

const { t } = useI18n()
const { busy, form, load, save } = useAssistantSettings()
const providerOptions = computed(() => [
  { label: 'Ollama', value: 'ollama' },
  { label: t('openaiCompatible' /* i18n: OpenAI 兼容 */), value: 'openai-compatible' },
])

onMounted(load)
</script>

<style scoped>
.assistant-settings {
  display: flex;
  flex-direction: column;
  gap: 10px;
  align-items: flex-start;
}

.assistant-settings__hint {
  margin: 0;
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}

.assistant-settings__field {
  display: grid;
  grid-template-columns: 96px minmax(0, 1fr);
  gap: 8px;
  align-items: center;
  width: 100%;
  font-size: var(--sm-font-base);
  color: var(--sm-color-text);
}
</style>
