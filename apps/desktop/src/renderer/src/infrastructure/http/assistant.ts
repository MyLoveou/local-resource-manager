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

export interface AssistantHistoryMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  createdAt: string
}

export async function listAssistantHistory(limit = 50): Promise<AssistantHistoryMessage[]> {
  const { data } = await client.get<AssistantHistoryMessage[]>('/ai/assistant/history', {
    params: { limit },
  })
  return data
}

export async function clearAssistantHistory(): Promise<number> {
  const { data } = await client.delete<{ deleted: number }>('/ai/assistant/history')
  return data.deleted
}

export async function streamAssistant(
  messages: AssistantMessage[],
  onDelta: (delta: string) => void,
): Promise<boolean> {
  const baseUrl = window.electron?.backend?.baseUrl ?? 'http://127.0.0.1:8000'
  const token = window.electron?.backend?.token
  const response = await fetch(`${baseUrl}/ai/assistant/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({
      messages: messages.map((message) => ({ role: message.role, content: message.content })),
    }),
  })
  if (!response.ok || !response.body) {
    throw new Error(`assistant stream failed: ${response.status}`)
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let fallback = false
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() ?? ''
    for (const line of lines) {
      const trimmed = line.trim()
      if (!trimmed.startsWith('data:')) continue
      const payload = trimmed.slice(5).trim()
      if (payload === '[DONE]') continue
      try {
        const parsed = JSON.parse(payload) as { delta?: string; fallback?: boolean }
        if (parsed.fallback) fallback = true
        if (parsed.delta) onDelta(parsed.delta)
      } catch {
        // ignore malformed event
      }
    }
  }
  return fallback
}
