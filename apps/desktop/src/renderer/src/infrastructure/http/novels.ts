/** 小说阅读：目录、原文渲染地址、清理规则与阅读进度。 */
import client from './client'

export interface NovelChapter {
  index: number
  title: string
  content: string
}

/** 扫描版 PDF 的后台文字识别状态；普通书籍为 null。 */
export interface NovelOcrState {
  taskId: string
  state: 'queued' | 'running' | 'done' | 'failed' | 'interrupted' | 'cancelled'
  done: number
  total: number
  percent: number
  totalPages: number
  truncated: boolean
  failedPages: number[]
  cached: boolean
  error: string | null
  retryable: boolean
}

export interface NovelBook {
  resourceId: number
  title: string
  author: string | null
  format: string
  contentUrl: string | null
  contentType: string | null
  chapters: NovelChapter[]
  ocr: NovelOcrState | null
}

export interface NovelRule {
  id: number
  name: string
  pattern: string
  replacement: string
  enabled: boolean
  builtin: boolean
}

export interface NovelRuleInput {
  name: string
  pattern: string
  replacement?: string
  enabled?: boolean
}

export interface NovelRuleHit {
  ruleId: number | null
  name: string
  matches: number
}

export interface NovelPreviewChapter {
  index: number
  title: string
  content: string
}

export interface NovelPreview {
  chapters: NovelPreviewChapter[]
  hits: NovelRuleHit[]
}

export interface NovelProgress {
  mode: 'native' | 'text'
  locatorType: 'text' | 'pdf' | 'epub'
  locator: string | null
  percent: number
  updatedAt?: string | null
}

export interface NovelEditLog {
  id: number
  chapterIndex: number
  action: string
  detail: string | null
  createdAt: string
}

export interface NovelOcrPage {
  index: number
  text: string
}

export interface NovelOcrResult {
  pages: NovelOcrPage[]
  totalPages: number
  truncated: boolean
  text: string
}

/** 后台识别已排队：轮询 getNovelOcrTask 拿进度与结果。 */
export interface NovelOcrStarted {
  taskId: string
  state: string
  engine: string
  cached: boolean
}

export interface NovelOcrTask {
  taskId: string
  engine: string
  state: string
  done: number
  total: number
  percent: number
  error: string | null
  pages: NovelOcrPage[]
  text: string
  totalPages: number
  truncated: boolean
  failedPages: number[]
  cached: boolean
  retryable: boolean
}

export function isOcrStarted(value: unknown): value is NovelOcrStarted {
  return typeof value === 'object' && value !== null && 'taskId' in value
}

export async function runNovelOcr(
  resourceId: number,
  body: { language?: string; maxPages?: number; psm?: number } = {},
): Promise<NovelOcrResult | NovelOcrStarted> {
  const { data } = await client.post<NovelOcrResult | NovelOcrStarted>('/library/novel/ocr', {
    resource_id: resourceId,
    language: body.language ?? 'chi_sim',
    max_pages: body.maxPages ?? 10,
    psm: body.psm ?? 3,
  })
  return data
}

export async function getNovelOcrTask(taskId: string): Promise<NovelOcrTask> {
  const { data } = await client.get<NovelOcrTask>(`/library/novel/ocr/tasks/${taskId}`)
  return data
}

export async function retryNovelOcrTask(taskId: string): Promise<NovelOcrTask> {
  const { data } = await client.post<NovelOcrTask>(`/library/novel/ocr/tasks/${taskId}/retry`)
  return data
}

export async function getNovel(resourceId: number): Promise<NovelBook> {
  const { data } = await client.get<NovelBook>(`/library/resources/${resourceId}/novel`)
  return data
}

export async function saveNovelChapter(
  resourceId: number,
  index: number,
  body: { content: string; title?: string | null },
): Promise<NovelChapter> {
  const { data } = await client.put<NovelChapter>(
    `/library/resources/${resourceId}/novel/chapters/${index}`,
    body,
  )
  return data
}

export async function resetNovelChapter(resourceId: number, index: number): Promise<NovelChapter> {
  const { data } = await client.delete<NovelChapter>(
    `/library/resources/${resourceId}/novel/chapters/${index}`,
  )
  return data
}

export async function getNovelHistory(resourceId: number): Promise<NovelEditLog[]> {
  const { data } = await client.get<NovelEditLog[]>(
    `/library/resources/${resourceId}/novel/history`,
  )
  return data
}

export async function listNovelRules(): Promise<NovelRule[]> {
  const { data } = await client.get<NovelRule[]>('/library/novel-rules')
  return data
}

export async function createNovelRule(body: NovelRuleInput): Promise<NovelRule> {
  const { data } = await client.post<NovelRule>('/library/novel-rules', body)
  return data
}

export async function updateNovelRule(
  ruleId: number,
  body: Partial<NovelRuleInput>,
): Promise<NovelRule> {
  const { data } = await client.patch<NovelRule>(`/library/novel-rules/${ruleId}`, body)
  return data
}

export async function deleteNovelRule(ruleId: number): Promise<void> {
  await client.delete(`/library/novel-rules/${ruleId}`)
}

export async function previewNovelRules(
  resourceId: number,
  rule?: NovelRuleInput | null,
): Promise<NovelPreview> {
  const { data } = await client.post<NovelPreview>(
    `/library/resources/${resourceId}/novel/preview-rules`,
    rule ?? null,
  )
  return data
}

export async function getNovelProgress(resourceId: number): Promise<NovelProgress> {
  const { data } = await client.get<NovelProgress>(
    `/library/resources/${resourceId}/novel/progress`,
  )
  return data
}

export async function saveNovelProgress(
  resourceId: number,
  body: NovelProgress,
): Promise<NovelProgress> {
  const { data } = await client.put<NovelProgress>(
    `/library/resources/${resourceId}/novel/progress`,
    body,
  )
  return data
}

export interface NovelAnnotation {
  id: number
  chapterIndex: number
  paragraphIndex: number
  startOffset: number
  endOffset: number
  text: string
  note: string
  color: string
  createdAt: string
}

export async function listNovelAnnotations(resourceId: number): Promise<NovelAnnotation[]> {
  const { data } = await client.get<NovelAnnotation[]>(
    `/library/resources/${resourceId}/novel/annotations`,
  )
  return data
}

export async function createNovelAnnotation(
  resourceId: number,
  body: {
    chapter_index: number
    paragraph_index: number
    start_offset: number
    end_offset: number
    text: string
    note?: string
    color?: string
  },
): Promise<NovelAnnotation> {
  const { data } = await client.post<NovelAnnotation>(
    `/library/resources/${resourceId}/novel/annotations`,
    body,
  )
  return data
}

export async function deleteNovelAnnotation(resourceId: number, id: number): Promise<void> {
  await client.delete(`/library/resources/${resourceId}/novel/annotations/${id}`)
}

export interface PdfAnnotation {
  id: number
  page: number
  note: string
  createdAt?: string | null
}

export async function listPdfAnnotations(resourceId: number): Promise<PdfAnnotation[]> {
  const { data } = await client.get<PdfAnnotation[]>(
    `/library/resources/${resourceId}/pdf-annotations`,
  )
  return data
}

export async function createPdfAnnotation(
  resourceId: number,
  page: number,
  note: string,
): Promise<PdfAnnotation> {
  const { data } = await client.post<PdfAnnotation>(
    `/library/resources/${resourceId}/pdf-annotations`,
    { page, note },
  )
  return data
}

export async function deletePdfAnnotation(resourceId: number, annotationId: number): Promise<void> {
  await client.delete(`/library/resources/${resourceId}/pdf-annotations/${annotationId}`)
}

/** 内置 RapidOCR 状态；`downloadUrl` 仅为旧字段兼容，恒为空串。 */
export interface OcrEngine {
  installed: boolean
  version: string | null
  path: string | null
  languages: string[]
  downloadUrl: string
}

export async function getOcrEngine(): Promise<OcrEngine> {
  const { data } = await client.get<OcrEngine>('/library/novel/ocr/engine')
  return data
}
