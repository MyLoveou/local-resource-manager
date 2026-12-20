import { t } from '@/i18n'
import type { components } from '@/domain/api-schema'
/** 任务中心 HTTP 客户端 */
import client from './client'
export type TaskItem = components['schemas']['TaskOut']
export async function listTasks(
  params: {
    active?: boolean
    state?: string
  } = {},
): Promise<TaskItem[]> {
  const { data } = await client.get<{
    items: TaskItem[]
  }>('/tasks', {
    params,
  })
  return data.items
}
export async function cancelTask(id: string): Promise<TaskItem> {
  const { data } = await client.post<TaskItem>(`/tasks/${id}/cancel`)
  return data
}
export async function retryTask(id: string): Promise<TaskItem> {
  const { data } = await client.post<TaskItem>(`/tasks/${id}/retry`)
  return data
}
export function taskKindLabel(kind: string): string {
  switch (kind) {
    case 'scrape':
      return t('scrape' /* i18n: 刮削 */)
    case 'import':
      return t('import' /* i18n: 导入 */)
    case 'ai_index':
      return t('aiIndex' /* i18n: AI 索引 */)
    case 'ai_subtitle-index':
      return t('subtitleIndex' /* i18n: 字幕索引 */)
    case 'ai_install':
    case 'ai_anime-install':
    case 'ai_vlm-pull':
      return t('aiModelInstall' /* i18n: AI 模型安装 */)
    case 'ocr_text':
      return t('ocrTextTask' /* i18n: 文字识别 */)
    case 'cover':
      return t('cover' /* i18n: 封面 */)
    case 'relocate':
      return t('relocateTask' /* i18n: 迁移数据目录 */)
    case 'update':
      return t('applicationUpdateTask' /* i18n: 应用更新 */)
    default:
      return kind.startsWith('ai_') ? 'AI' : kind
  }
}
