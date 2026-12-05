import { t } from '@/i18n'
/**
 * 抓取领域类型（与后端 OpenAPI 契约对齐）
 * 后端对应：apps/backend/app/scrape/domain/models.py
 */

import type { ResourceType, WorkCatalog } from './resource'
import { capabilityFor } from './capabilities'

const QUERY_COPY = {
  video: {
    placeholder: 'bvNumberAvNumberVideoLink' /* i18n: BV号、av、视频链接或名称 */,
    emptyHint: 'enterABvNumberLinkOr' /* i18n: 请填写 BV 号、链接或视频名称 */,
  },
  work: {
    placeholder: 'workTitleOrBangumiLinkId' /* i18n: 作品名或 Bangumi 链接/ID（留空按标题搜） */,
    emptyHint: 'enterAWorkTitleOrBangumi' /* i18n: 请填写作品名或 Bangumi 链接/ID */,
  },
  book: {
    placeholder: 'bookTitleOrAuthor' /* i18n: 书名或作者（留空按标题搜） */,
    emptyHint: 'enterABookTitleOrAuthor' /* i18n: 请填写书名或作者 */,
  },
}

function scrapeQueryKind(type?: ResourceType | null) {
  const policy = capabilityFor(type)?.scrape
  return policy && 'query' in policy ? policy.query : undefined
}

export function canScrapeResourceType(type?: ResourceType | null): boolean {
  return scrapeQueryKind(type) !== undefined
}

export function scrapeQueryPlaceholder(type?: ResourceType | null): string {
  return t(QUERY_COPY[scrapeQueryKind(type) ?? 'video'].placeholder)
}
export function scrapeQueryEmptyHint(type?: ResourceType | null): string {
  return t(QUERY_COPY[scrapeQueryKind(type) ?? 'video'].emptyHint)
}
export function scrapeUnavailableLabel(type?: ResourceType | null): string | undefined {
  const policy = capabilityFor(type)?.scrape
  return policy && 'unavailableLabel' in policy ? t(policy.unavailableLabel) : undefined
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
