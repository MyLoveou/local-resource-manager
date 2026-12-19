/**
 * 刮削端点（/scrape）
 */
import client from './client'
import type { Candidate, ScrapeJob, ScrapePreview, ScrapeSelect } from '@/domain'

const scrapeOpts = { timeout: 60000 }

/**
 * 经鉴权代理取封面字节。
 *
 * `/scrape/proxy-image` 需要 Bearer token，而 `<img src>` 不能带请求头；
 * 调用方用 axios（自带 Authorization）取回 Blob，再转成临时 object URL。
 */
export async function fetchScrapeImage(url: string): Promise<Blob> {
  const { data } = await client.get<Blob>('/scrape/proxy-image', {
    params: { url },
    responseType: 'blob',
    ...scrapeOpts,
  })
  return data
}

export async function createScrapeJob(
  resourceId: number,
  force = false,
  query?: string,
  season?: number | null,
): Promise<ScrapeJob> {
  const trimmed = query?.trim()
  const { data } = await client.post<ScrapeJob>(
    '/scrape/jobs',
    { resourceId, query: trimmed || undefined, season: season ?? undefined },
    { params: { force: force || Boolean(trimmed) }, ...scrapeOpts },
  )
  return data
}

export async function getScrapeJob(jobId: number): Promise<ScrapeJob> {
  const { data } = await client.get<ScrapeJob>(`/scrape/jobs/${jobId}`, scrapeOpts)
  return data
}

export async function listScrapeCandidates(jobId: number): Promise<Candidate[]> {
  const { data } = await client.get<Candidate[]>(`/scrape/jobs/${jobId}/candidates`, scrapeOpts)
  return data
}

export async function previewScrapeCandidate(
  jobId: number,
  candidateId: number,
): Promise<ScrapePreview> {
  const { data } = await client.get<ScrapePreview>(
    `/scrape/jobs/${jobId}/candidates/${candidateId}/preview`,
    scrapeOpts,
  )
  return data
}

export async function selectScrapeCandidate(jobId: number, body: ScrapeSelect): Promise<ScrapeJob> {
  const { data } = await client.post<ScrapeJob>(`/scrape/jobs/${jobId}/select`, body, scrapeOpts)
  return data
}

export async function getLatestScrapeJob(
  resourceId: number,
  season?: number | null,
): Promise<ScrapeJob> {
  const { data } = await client.get<ScrapeJob>(`/scrape/resources/${resourceId}/latest-job`, {
    params: { season: season ?? undefined },
    ...scrapeOpts,
  })
  return data
}
