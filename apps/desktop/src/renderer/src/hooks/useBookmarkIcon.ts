import client from '@/infrastructure/http/client'
import { resolveLibraryMediaUrl } from '@/infrastructure/http/mediaUrl'

/** Same-origin icon URL; the backend proxies and caches the site favicon. */
export function bookmarkIconUrl(bookmarkId: number): string {
  return bookmarkId ? resolveLibraryMediaUrl(`/library/bookmarks/${bookmarkId}/icon`) : ''
}

const MAX_ICON_FETCHES = 2
const iconUrls = new Map<number, string>()
const pending = new Map<number, Promise<string | null>>()
let active = 0
const waiting: Array<() => void> = []

function acquire(): Promise<void> {
  if (active < MAX_ICON_FETCHES) {
    active += 1
    return Promise.resolve()
  }
  return new Promise((resolve) => waiting.push(resolve))
}

function release(): void {
  const next = waiting.shift()
  if (next) next()
  else active -= 1
}

/**
 * 书签图标走一个小并发队列（最多 2 个 blob 请求）。
 *
 * Why: 导入 400+ 书签时每个卡片一个 `<img>` 会瞬间发起几百个请求，浏览器
 * 对同一 host 只有 6 个连接；后端 favicon 抓取最长 ~8s 且可能全卡住，
 * 结果 batch-delete 这样的普通请求在后边排队到 10s 超时。
 */
export function loadBookmarkIcon(bookmarkId: number): Promise<string | null> {
  const cached = iconUrls.get(bookmarkId)
  if (cached) return Promise.resolve(cached)
  const existing = pending.get(bookmarkId)
  if (existing) return existing
  const task = (async () => {
    await acquire()
    try {
      const response = await client.get<Blob>(`/library/bookmarks/${bookmarkId}/icon`, {
        responseType: 'blob',
        timeout: 20000,
      })
      const url = URL.createObjectURL(response.data)
      iconUrls.set(bookmarkId, url)
      return url
    } catch {
      return null
    } finally {
      release()
      pending.delete(bookmarkId)
    }
  })()
  pending.set(bookmarkId, task)
  return task
}
