import { resolveLibraryMediaUrl } from '@/infrastructure/http/mediaUrl'

/** Same-origin icon URL; the backend proxies and caches the site favicon. */
export function bookmarkIconUrl(bookmarkId: number): string {
  return bookmarkId ? resolveLibraryMediaUrl(`/library/bookmarks/${bookmarkId}/icon`) : ''
}
