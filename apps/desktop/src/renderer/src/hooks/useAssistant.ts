import { reactive, ref } from 'vue'
import { notify } from '@/application/notify'
import { t } from '@/i18n'
import {
  clearAssistantHistory,
  getAssistantSettings,
  listAssistantHistory,
  saveAssistantSettings,
  streamAssistant,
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
    messages.value.push({ role: 'assistant', content: '' })
    const index = messages.value.length - 1
    sending.value = true
    try {
      fallback.value = await streamAssistant(messages.value.slice(0, -1), (delta) => {
        const current = messages.value[index]
        if (current) current.content += delta
      })
    } catch (error) {
      messages.value.splice(index, 1)
      notify.fromError(error, { context: t('aiAssistant' /* i18n: AI 助手 */) })
    } finally {
      sending.value = false
    }
  }

  async function loadHistory(): Promise<void> {
    try {
      const history = await listAssistantHistory()
      if (history.length) {
        messages.value = history.map((item) => ({ role: item.role, content: item.content }))
      }
    } catch {
      // history is optional
    }
  }

  async function clear(): Promise<void> {
    try {
      await clearAssistantHistory()
    } catch {
      // clearing history should not block the UI
    }
    messages.value = []
    fallback.value = false
  }

  function reset(): void {
    messages.value = []
    fallback.value = false
  }

  return { messages, sending, fallback, send, loadHistory, clear, reset }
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

/** 是否已配置可用模型（用于隐藏入口，避免把设置入口也藏掉）。 */
export function useAssistantConfigured() {
  const configured = ref(false)
  async function refresh(): Promise<void> {
    try {
      const settings = await getAssistantSettings()
      configured.value = Boolean(settings.model?.trim())
    } catch {
      configured.value = false
    }
  }
  return { configured, refresh }
}
