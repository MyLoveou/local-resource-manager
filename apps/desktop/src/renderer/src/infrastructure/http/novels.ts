/** 小说阅读：目录、原文渲染地址、清理规则与阅读进度。 */
import client from './client'

export interface NovelChapter {
  index: number
  title: string
  content: string
}

export interface NovelBook {
  resourceId: number
  title: string
  author: string | null
  format: string
  contentUrl: string | null
  contentType: string | null
  chapters: NovelChapter[]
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
