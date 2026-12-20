/**
 * 通用系列端点（infrastructure/http · 后端 /library/franchises）
 *
 * 与番剧的季/集无关：成员是任意类型资源，按手动顺序排列。
 */
import client from './client'
import type { ResourceType } from '@/domain'

export interface FranchiseItem {
  resourceId: number
  title: string
  type: ResourceType
  coverPath?: string | null
  position: number
  note?: string | null
}

export interface Franchise {
  id?: number
  name: string
  description?: string | null
  coverFileId?: number | null
  coverPath?: string | null
  memberCount: number
  items: FranchiseItem[]
  createdAt?: string | null
  updatedAt?: string | null
}

export async function listFranchises(): Promise<Franchise[]> {
  const { data } = await client.get<{ items: Franchise[] }>('/library/franchises')
  return data.items
}

export async function getFranchise(id: number): Promise<Franchise> {
  const { data } = await client.get<Franchise>(`/library/franchises/${id}`)
  return data
}

export async function createFranchise(body: {
  name: string
  description?: string | null
}): Promise<Franchise> {
  const { data } = await client.post<Franchise>('/library/franchises', body)
  return data
}

export async function patchFranchise(
  id: number,
  body: { name?: string; description?: string | null },
): Promise<Franchise> {
  const { data } = await client.patch<Franchise>(`/library/franchises/${id}`, body)
  return data
}

export async function deleteFranchise(id: number): Promise<void> {
  await client.delete(`/library/franchises/${id}`)
}

export async function addFranchiseItem(
  id: number,
  resourceId: number,
  note?: string,
): Promise<FranchiseItem> {
  const { data } = await client.post<FranchiseItem>(`/library/franchises/${id}/items`, {
    resource_id: resourceId,
    note,
  })
  return data
}

export async function removeFranchiseItem(id: number, resourceId: number): Promise<void> {
  await client.delete(`/library/franchises/${id}/items/${resourceId}`)
}

export async function reorderFranchiseItems(id: number, resourceIds: number[]): Promise<Franchise> {
  const { data } = await client.patch<Franchise>(`/library/franchises/${id}/items/order`, {
    resource_ids: resourceIds,
  })
  return data
}
