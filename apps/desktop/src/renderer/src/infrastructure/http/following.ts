/** 追更提醒：已开始观看但未看完的系列。 */
import client from './client'

export interface FollowingItem {
  resourceId: number
  title: string
  type: string
  total: number
  watched: number
  remaining: number
  lastWatched: string | null
  nextLabel: string
  nextTitle: string | null
}

export async function listFollowing(): Promise<FollowingItem[]> {
  const { data } = await client.get<{ items: FollowingItem[] }>('/library/following')
  return data.items
}
