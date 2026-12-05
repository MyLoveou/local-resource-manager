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
