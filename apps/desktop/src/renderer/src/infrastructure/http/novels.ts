/** 小说阅读：按章返回目录与正文。 */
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
  chapters: NovelChapter[]
}

export async function getNovel(resourceId: number): Promise<NovelBook> {
  const { data } = await client.get<NovelBook>(`/library/resources/${resourceId}/novel`)
  return data
}
