/**
 * 工作目录、备注、消费记录（/library）
 */
import client from './client'
import { invalidateResourceCache, rememberDetail } from './resources'
import type { Resource } from '@/domain'

export async function createWorkDirectory(path: string): Promise<Resource> {
  const { data } = await client.post<Resource>('/library/work-directories', { path })
  return rememberDetail(data)
}

export async function createWorkNote(
  resourceId: number,
  title: string,
  content: string,
): Promise<Resource> {
  const { data } = await client.post<Resource>(`/library/resources/${resourceId}/notes`, {
    title,
    content,
  })
  invalidateResourceCache(resourceId)
  return rememberDetail(data)
}

export async function deleteWorkNote(resourceId: number, noteId: string): Promise<Resource> {
  const { data } = await client.delete<Resource>(`/library/resources/${resourceId}/notes/${noteId}`)
  invalidateResourceCache(resourceId)
  return rememberDetail(data)
}

export async function postConsumption(resourceId: number, action: string): Promise<void> {
  await client.post('/library/consumptions', { resourceId, action })
}

export interface WorkTreeEntry {
  name: string
  path: string
  isDir: boolean
  size?: number | null
  modified?: string | null
  children: WorkTreeEntry[]
}

export interface WorkTree {
  root: string
  entries: WorkTreeEntry[]
  truncated: boolean
}

export async function getWorkTree(resourceId: number): Promise<WorkTree> {
  const { data } = await client.get<WorkTree>(`/library/resources/${resourceId}/tree`)
  return data
}

export interface WorkConfig {
  resourceId: number
  status: 'active' | 'paused' | 'done' | 'archived'
  priority: 'low' | 'medium' | 'high'
  notes: string
  lastPath: string
}

export async function getWorkConfig(resourceId: number): Promise<WorkConfig> {
  const { data } = await client.get<WorkConfig>(`/library/resources/${resourceId}/work-config`)
  return data
}

export async function putWorkConfig(
  resourceId: number,
  body: Omit<WorkConfig, 'resourceId'>,
): Promise<WorkConfig> {
  const { data } = await client.put<WorkConfig>(
    `/library/resources/${resourceId}/work-config`,
    body,
  )
  return data
}
