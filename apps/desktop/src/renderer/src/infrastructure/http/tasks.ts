import { t } from '@/i18n'
/** 任务中心 HTTP 客户端 */
import client from './client'
export interface TaskItem {
  id: string
  kind: string
  resourceId?: number | null
  title: string
  state: string
  done: number
  total: number
  percent: number
  attempts: number
  error?: string | null
  createdAt?: string | null
  startedAt?: string | null
  finishedAt?: string | null
}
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
      return t('30a1b98cbc6eb7d1')
    case 'import':
      return t('937222df3c4b7aa5')
    case 'ai_index':
      return t('9c7b3242c31ccf7b')
    case 'cover':
      return t('58f9578337079e9e')
    default:
      return kind
  }
}
