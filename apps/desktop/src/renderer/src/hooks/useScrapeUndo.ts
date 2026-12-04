import client from '@/infrastructure/http/client'
import { invalidateResourceCache } from '@/infrastructure/http/resources'
export async function undoScrapedText(id: number, season?: number | null) {
  const { data } = await client.post<{ restored: string[] }>(
    '/scrape/resources/' + id + '/undo-text',
    null,
    { params: { season } },
  )
  invalidateResourceCache(id)
  return data.restored.length
}
