/** 作者聚合：跨类型列出作者与作品数。 */
import client from './client'
import type { ResourceType } from '@/domain'

export interface AuthorSummary {
  name: string
  count: number
  typeCount: number
}

export interface CreditItem {
  id: number
  title: string
  type: ResourceType
  role?: string | null
}

export interface CreditGroup {
  type: ResourceType
  items: CreditItem[]
}

export interface AuthorProfile {
  name: string
  count: number
  typeCount: number
  groups: CreditGroup[]
}

export interface AuthorProfileData {
  name: string
  bio: string
  avatarUrl: string
  links: string[]
  updatedAt: string | null
}

export async function listAuthors(q?: string, type?: ResourceType | ''): Promise<AuthorSummary[]> {
  const params: Record<string, string> = {}
  if (q) params.q = q
  if (type) params.type = type
  const { data } = await client.get<{ authors: AuthorSummary[] }>('/library/authors', { params })
  return data.authors
}

export async function getAuthor(name: string): Promise<AuthorProfile> {
  const { data } = await client.get<AuthorProfile>(`/library/authors/${encodeURIComponent(name)}`)
  return data
}

export async function getAuthorProfile(name: string): Promise<AuthorProfileData> {
  const { data } = await client.get<AuthorProfileData>(
    `/library/authors/${encodeURIComponent(name)}/profile`,
  )
  return data
}

export async function saveAuthorProfile(
  name: string,
  payload: { bio: string; avatarUrl: string; links: string[] },
): Promise<AuthorProfileData> {
  const { data } = await client.put<AuthorProfileData>(
    `/library/authors/${encodeURIComponent(name)}/profile`,
    { bio: payload.bio, avatar_url: payload.avatarUrl, links: payload.links },
  )
  return data
}
