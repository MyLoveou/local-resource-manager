/** 提示词工作台 HTTP 客户端 */
import client from './client'

export interface PromptLibrary {
  models: Record<
    string,
    { name: string; prefix?: string; negative?: string; params?: Record<string, unknown> }
  >
  categories: { id: string; name: string; icon: string; tags: { en: string; zh: string }[] }[]
  characters: { game: string; name: string; tag: string; charZh: string; auto: string }[]
  presets: { name: string; desc: string; cat: string; tags: { en: string; zh: string }[] }[]
  templates: { id: string; name: string; desc: string; tags: { en: string; zh: string }[] }[]
  danbooru?: {
    en: string
    zh: string
    count: number
    aliases: string[]
    nsfw: boolean
    cat: string
  }[]
  rules: Record<string, unknown>
  pinyin: Record<string, string>
}

export interface PromptSave {
  id: number
  title: string
  model: string
  positive: string
  negative: string
  note?: string | null
  params?: Record<string, unknown> | null
  categories?: string[] | null
  favorite: boolean
  image_data?: string | null
  created_at: string
  updated_at: string
}

/** 复制/生成历史（prompt_history）：pinned 由后端转成布尔。 */
export interface PromptHistoryItem {
  id: number
  model: string
  positive: string
  negative: string
  save_id?: number | null
  pinned: boolean
  created_at: string
}

/** 用户自建标签（prompt_custom_tags），升级内置库不会覆盖。 */
export interface PromptCustomTag {
  id: number
  en: string
  zh?: string | null
  category: string
  created_at: string
}

/** 用户自建预设（prompt_custom_presets）；标签存在 tags_text，逗号分隔。 */
export interface PromptCustomPreset {
  id: number
  name: string
  category?: string | null
  tags_text: string
  created_at: string
}

export async function getPromptLibrary(): Promise<PromptLibrary> {
  const { data } = await client.get<PromptLibrary>('/prompts/library')
  return data
}

export async function getPromptSettings(): Promise<Record<string, unknown>> {
  const { data } = await client.get<Record<string, unknown>>('/prompts/settings')
  return data
}

export async function putPromptSettings(values: Record<string, unknown>): Promise<void> {
  await client.put('/prompts/settings', values)
}

export interface PromptSaveQuery {
  q?: string
  tag?: string
  favorite?: boolean
  limit?: number
  offset?: number
  summary?: boolean
}
export async function listPromptSaves(params: PromptSaveQuery = {}) {
  const { data } = await client.get<{ items: PromptSave[] }>('/prompts/saves', { params })
  return data.items
}

export async function createPromptSave(body: {
  title: string
  model: string
  positive: string
  negative: string
  note?: string
  params?: Record<string, unknown>
  favorite?: boolean
  tags?: string[]
  image_data?: string
}): Promise<{ id: number }> {
  const { data } = await client.post<{ id: number }>('/prompts/saves', body)
  return data
}

export async function deletePromptSave(id: number): Promise<void> {
  await client.delete(`/prompts/saves/${id}`)
}

export async function copyPromptSave(id: number): Promise<{ id: number }> {
  const { data } = await client.post<{ id: number }>(`/prompts/saves/${id}/copy`)
  return data
}

export async function patchPromptSave(id: number, body: Record<string, unknown>): Promise<void> {
  await client.patch(`/prompts/saves/${id}`, body)
}

export async function addPromptHistory(body: {
  model: string
  positive: string
  negative: string
  saveId?: number | null
}): Promise<void> {
  await client.post('/prompts/history', body)
}

export async function listPromptHistory(): Promise<PromptHistoryItem[]> {
  const { data } = await client.get<{ items: PromptHistoryItem[] }>('/prompts/history')
  return data.items
}

export async function pinPromptHistory(id: number, pinned: boolean): Promise<void> {
  await client.post(`/prompts/history/${id}/pin`, { pinned })
}

export async function listCustomTags(): Promise<PromptCustomTag[]> {
  const { data } = await client.get<{ items: PromptCustomTag[] }>('/prompts/custom/tags')
  return data.items
}

export async function addCustomTag(body: {
  en: string
  zh?: string
  category?: string
}): Promise<{ id: number }> {
  const { data } = await client.post<{ id: number }>('/prompts/custom/tags', body)
  return data
}

export async function deleteCustomTag(id: number): Promise<void> {
  await client.delete(`/prompts/custom/tags/${id}`)
}

export async function listCustomPresets(): Promise<PromptCustomPreset[]> {
  const { data } = await client.get<{ items: PromptCustomPreset[] }>('/prompts/custom/presets')
  return data.items
}

export async function addCustomPreset(body: {
  name: string
  category?: string
  tags: string
}): Promise<{ id: number }> {
  const { data } = await client.post<{ id: number }>('/prompts/custom/presets', body)
  return data
}

export async function deleteCustomPreset(id: number): Promise<void> {
  await client.delete(`/prompts/custom/presets/${id}`)
}

export async function exportPrompts(): Promise<Record<string, unknown>> {
  const { data } = await client.get<Record<string, unknown>>('/prompts/export')
  return data
}

export async function importPrompts(payload: Record<string, unknown>): Promise<{
  saves: number
  customTags: number
  customPresets: number
  skipped: number
}> {
  const { data } = await client.post('/prompts/import', payload)
  return data
}

export async function exportPromptLibrary(): Promise<Record<string, unknown>> {
  const { data } = await client.get<Record<string, unknown>>('/prompts/library/export')
  return data
}

export async function importPromptLibrary(payload: Record<string, unknown>): Promise<{
  categories: number
  characters: number
  presets: number
  templates: number
  danbooru: number
  path: string
}> {
  const { data } = await client.post('/prompts/library/import', payload)
  return data
}
