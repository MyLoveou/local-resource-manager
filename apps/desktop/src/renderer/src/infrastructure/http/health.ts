/** 库健康报告：只读聚合，不修改数据。 */
import client from './client'
import type { ResourceType } from '@/domain'

export interface HealthSample {
  id: number
  type: string
  title: string
}

export interface HealthCheck {
  key: string
  count: number
  samples: HealthSample[]
}

export interface HealthReport {
  total: number
  checks: HealthCheck[]
}

export async function getLibraryHealth(type?: ResourceType | ''): Promise<HealthReport> {
  const { data } = await client.get<HealthReport>('/library/health/report', {
    params: type ? { type } : {},
  })
  return data
}

export interface HealthFixItem {
  resourceId: number
  title: string
  status: 'fixed' | 'skipped' | 'failed' | 'planned'
  message: string
}

export interface HealthFixResult {
  fixed: number
  skipped: number
  failed: number
  items: HealthFixItem[]
}

export async function fixLibraryHealth(
  key: string,
  resourceIds?: number[],
  dryRun = false,
): Promise<HealthFixResult> {
  const { data } = await client.post<HealthFixResult>('/library/health/fix', {
    key,
    resource_ids: resourceIds,
    dry_run: dryRun,
  })
  return data
}

export interface HealthIssue {
  id: number
  title: string
  type: string
  path?: string | null
  reason?: string | null
}

export interface HealthIssues {
  key: string
  label: string
  total: number
  items: HealthIssue[]
}

export async function getHealthIssues(key: string, limit = 100): Promise<HealthIssues> {
  const { data } = await client.get<HealthIssues>(`/library/health/issues/${key}`, {
    params: { limit },
  })
  return data
}

export interface ReprocessResult {
  processed: number
  metadata: number
  missing: number
}

export async function reprocessHealth(limit = 50): Promise<ReprocessResult> {
  const { data } = await client.post<ReprocessResult>('/library/health/reprocess', null, {
    params: { limit },
  })
  return data
}

export interface DuplicateTitleGroup {
  type: string
  key: string
  count: number
  titles: string[]
}

export async function listDuplicateTitles(): Promise<DuplicateTitleGroup[]> {
  const { data } = await client.get<DuplicateTitleGroup[]>('/library/health/duplicates')
  return data
}

export async function openHealthFolder(resourceId: number): Promise<boolean> {
  const { data } = await client.post<{ opened: boolean }>('/library/health/open-folder', {
    resource_id: resourceId,
  })
  return data.opened
}
