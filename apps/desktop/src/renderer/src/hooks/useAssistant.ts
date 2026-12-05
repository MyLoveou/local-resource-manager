import { reactive, ref } from 'vue'
import { notify } from '@/application/notify'
import { t } from '@/i18n'
import {
  chatAssistant,
  getAssistantSettings,
  saveAssistantSettings,
  type AssistantMessage,
  type AssistantSettings,
} from '@/infrastructure/http/assistant'

/** 聊天状态：模型不可用时后端返回内置说明，前端只展示 fallback 标记。 */
export function useAssistantChat() {
  const messages = ref<AssistantMessage[]>([])
  const sending = ref(false)
  const fallback = ref(false)

  async function send(content: string): Promise<void> {
    const text = content.trim()
    if (!text || sending.value) return
    messages.value.push({ role: 'user', content: text })
    sending.value = true
    try {
      const reply = await chatAssistant(messages.value)
      messages.value.push({ role: 'assistant', content: reply.reply })
      fallback.value = reply.fallback
    } catch (error) {
      notify.fromError(error, { context: t('aiAssistant' /* i18n: AI 助手 */) })
    } finally {
      sending.value = false
    }
  }

  function reset(): void {
    messages.value = []
    fallback.value = false
  }

  return { messages, sending, fallback, send, reset }
}

/** 设置表单：读一次、保存一次，保存后以后端返回值回填。 */
export function useAssistantSettings() {
  const busy = ref(false)
  const form = reactive<AssistantSettings>({
    provider: 'ollama',
    baseUrl: '',
    model: '',
    apiKey: '',
  })

  async function load(): Promise<void> {
    try {
      Object.assign(form, await getAssistantSettings())
    } catch (error) {
      notify.fromError(error, { context: t('aiAssistant' /* i18n: AI 助手 */) })
    }
  }

  async function save(): Promise<void> {
    busy.value = true
    try {
      Object.assign(form, await saveAssistantSettings({ ...form }))
      notify.toast.success(t('saved' /* i18n: 已保存 */))
    } catch (error) {
      notify.fromError(error, { context: t('aiAssistant' /* i18n: AI 助手 */) })
    } finally {
      busy.value = false
    }
  }

  return { busy, form, load, save }
}
