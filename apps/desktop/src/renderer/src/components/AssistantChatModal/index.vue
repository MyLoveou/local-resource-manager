<template>
  <n-modal
    class="sm-dialog--md"
    :show="show"
    preset="card"
    :title="t('aiAssistant' /* i18n: AI 助手 */)"
    @update:show="emit('update:show', $event)"
  >
    <div class="assistant">
      <div ref="listRef" class="assistant__list">
        <div
          v-for="(message, index) in messages"
          :key="index"
          :class="['assistant__row', message.role]"
        >
          <div class="assistant__bubble">{{ message.content }}</div>
        </div>
        <div v-if="fallback" class="assistant__note">
          {{ t('assistantFallback' /* i18n: 模型未连接，以上为内置说明。 */) }}
        </div>
      </div>
      <n-input
        v-model:value="draft"
        type="textarea"
        :autosize="{ minRows: 2, maxRows: 4 }"
        :placeholder="t('assistantPlaceholder' /* i18n: 问点什么，例如「怎么给番剧刮削」 */)"
        :disabled="sending"
        @keydown.enter.exact.prevent="send"
      />
      <div class="assistant__actions">
        <span class="assistant__hint">
          {{ t('assistantModelHint' /* i18n: 模型与地址可在 设置 → AI 助手中修改 */) }}
        </span>
        <n-button size="small" quaternary :disabled="sending || !messages.length" @click="clear">
          {{ t('clear' /* i18n: 清空 */) }}
        </n-button>
        <n-button
          size="small"
          type="primary"
          :loading="sending"
          :disabled="!draft.trim()"
          @click="send"
        >
          {{ t('send' /* i18n: 发送 */) }}
        </n-button>
      </div>
    </div>
  </n-modal>
</template>

<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NModal } from 'naive-ui'
import { useAssistantChat } from '@/hooks/useAssistant'

const { t } = useI18n()
const props = defineProps<{ show: boolean }>()
const emit = defineEmits<{ 'update:show': [boolean] }>()

const {
  messages,
  sending,
  fallback,
  send: sendMessage,
  loadHistory,
  clear,
  reset,
} = useAssistantChat()
const draft = ref('')
const listRef = ref<HTMLElement | null>(null)

watch(
  () => props.show,
  (visible) => {
    if (visible) void loadHistory()
  },
)

async function scrollToBottom(): Promise<void> {
  await nextTick()
  const list = listRef.value
  if (list) list.scrollTop = list.scrollHeight
}

async function send(): Promise<void> {
  if (!draft.value.trim() || sending.value) return
  const content = draft.value
  draft.value = ''
  await scrollToBottom()
  await sendMessage(content)
  await scrollToBottom()
}

defineExpose({ reset })
</script>

<style scoped>
.assistant {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.assistant__list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 360px;
  overflow: auto;
  padding: 4px;
}

.assistant__row {
  display: flex;
}

.assistant__row.user {
  justify-content: flex-end;
}

.assistant__bubble {
  max-width: 86%;
  padding: 8px 10px;
  border-radius: var(--sm-radius-control);
  font-size: var(--sm-font-base);
  line-height: 1.55;
  white-space: pre-wrap;
  background: var(--sm-color-bg-muted);
  color: var(--sm-color-text);
}

.assistant__row.user .assistant__bubble {
  background: var(--sm-color-primary);
  color: var(--sm-color-on-media);
}

.assistant__note {
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}

.assistant__actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.assistant__hint {
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}
</style>
