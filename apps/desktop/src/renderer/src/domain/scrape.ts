import { t } from '@/i18n'
/**
 * 抓取领域类型（与后端 OpenAPI 契约对齐）
 * 后端对应：apps/backend/app/scrape/domain/models.py
 */

import type { ResourceType, WorkCatalog } from './resource'

/** 哪些类型的刮削值得让用户改搜索词（图片必须是链接）。 */
export function needsScrapeQuery(type?: ResourceType | null): boolean {
  return type === 'video' || type === 'image' || type === 'anime' || type === 'av'
}
export function scrapeQueryPlaceholder(type?: ResourceType | null): string {
  if (type === 'image') return t('093918ae18f4bf65')
  if (type === 'anime' || type === 'av') return t('a4e5133fa1188bad')
  return t('15c6eddba5aec76d')
}
export function scrapeQueryEmptyHint(type?: ResourceType | null): string {
  if (type === 'image') return t('18a1e59cc52d85f7')
  if (type === 'anime' || type === 'av') return t('9d969a68a32f0d94')
  return t('0794159488f9fd94')
}

/** 抓取任务状态机 */
export type ScrapeJobStatus = 'queued' | 'running' | 'done' | 'failed'

/** 元数据抓取任务 */
export interface ScrapeJob {
  id?: number
  resourceId: number
  status: ScrapeJobStatus
  startedAt?: string | null
  finishedAt?: string | null
  error?: string | null
  matchCount: number
  query?: string | null
  /** 目标季；null/undefined = 作品级 */
  season?: number | null
}

/** 抓取候选（搜索结果条目） */
export interface Candidate {
  id?: number
  jobId: number
  title: string
  url: string
  thumbnailUrl?: string | null
  source: string
  relevance?: number | null
  selected: boolean
  createdAt?: string | null
}
export interface ScrapeCurrent {
  title: string
  synopsis?: string | null
  author?: string | null
  tags: string[]
  catalogSummary?: string | null
}
export interface ScrapePreview {
  title: string
  synopsis?: string | null
  author?: string | null
  tags: string[]
  coverUrls: string[]
  catalog?: WorkCatalog | null
  catalogSummary?: string | null
  sourceRef?: string
  userCoverLocked?: boolean
  current?: ScrapeCurrent
}
export interface ScrapeSelect {
  candidateId: number
  /** 指定时只写这一季的元数据 */
  season?: number | null
  coverUrl?: string | null
  applyTitle?: boolean
  applySynopsis?: boolean
  applyAuthor?: boolean
  applyTags?: boolean
  applyCatalog?: boolean
  applyCover?: boolean
  replaceUserCover?: boolean
}
