import client from '@/infrastructure/http/client'
import { invalidateResourceCache } from '@/infrastructure/http/resources'

/** 撤销接口返回值：字段名清单，手改过的字段进 skipped。 */
export interface ScrapeUndoResult {
  restored: string[]
  skipped: string[]
}

export async function undoScrapedText(
  id: number,
  season?: number | null,
): Promise<ScrapeUndoResult> {
  const { data } = await client.post<ScrapeUndoResult>(
    '/scrape/resources/' + id + '/undo-text',
    null,
    { params: { season } },
  )
  invalidateResourceCache(id)
  return { restored: data?.restored ?? [], skipped: data?.skipped ?? [] }
}
