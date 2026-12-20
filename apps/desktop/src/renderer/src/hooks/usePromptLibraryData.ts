/**
 * 提示词库数据访问：把 infrastructure 调用收口到 hook，页面只关心状态。
 *
 * 页面不再直接依赖 @/infrastructure/http/prompts；类型也从这里转出。
 */
import {
  addPromptHistory,
  getPromptLibrary,
  getPromptSettings,
  listPromptSaves,
  putPromptSettings,
  type PromptHistoryItem,
  type PromptLibrary,
  type PromptSave,
  type PromptSaveQuery,
} from '@/infrastructure/http/prompts'

export { createPromptSave, patchPromptSave, deletePromptSave } from '@/infrastructure/http/prompts'
export type { PromptHistoryItem, PromptLibrary, PromptSave }

export function loadPromptLibrary(): Promise<PromptLibrary> {
  return getPromptLibrary()
}

export function loadPromptSettings(): Promise<Record<string, unknown>> {
  return getPromptSettings()
}

export async function loadPromptSaves(params: PromptSaveQuery = {}): Promise<PromptSave[]> {
  return listPromptSaves(params)
}

export function recordPromptHistory(body: {
  model: string
  positive: string
  negative: string
}): Promise<void> {
  return addPromptHistory(body)
}

/** 提示词设置写回：domain 不再直接依赖 HTTP，页面从 hooks 拿这个入口。 */
export function persistShowNsfw(value: boolean): Promise<void> {
  return putPromptSettings({ showNsfw: value })
}
