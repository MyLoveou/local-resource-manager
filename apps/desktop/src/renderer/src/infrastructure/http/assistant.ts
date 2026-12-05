import client from './client'

export interface AssistantSettings {
  provider: string
  baseUrl: string
  model: string
  apiKey: string
}

export interface AssistantMessage {
  role: 'user' | 'assistant'
  content: string
}

export interface AssistantReply {
  reply: string
  fallback: boolean
  provider: string
  model: string
}

export async function getAssistantSettings(): Promise<AssistantSettings> {
  const { data } = await client.get<AssistantSettings>('/ai/assistant/settings')
  return data
}

export async function saveAssistantSettings(
  payload: AssistantSettings,
): Promise<AssistantSettings> {
  const { data } = await client.put<AssistantSettings>('/ai/assistant/settings', {
    provider: payload.provider,
    base_url: payload.baseUrl,
    model: payload.model,
    api_key: payload.apiKey,
  })
  return data
}

export async function chatAssistant(messages: AssistantMessage[]): Promise<AssistantReply> {
  const { data } = await client.post<AssistantReply>('/ai/assistant/chat', {
    messages: messages.map((message) => ({ role: message.role, content: message.content })),
  })
  return data
}
