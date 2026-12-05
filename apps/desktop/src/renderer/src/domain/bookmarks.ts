export interface BookmarkEntry {
  title: string
  url: string
  folder: string
}

function walk(node: Element | null, folder: string, out: BookmarkEntry[]): void {
  if (!node) return
  for (const element of Array.from(node.children)) {
    if (element.tagName === 'DT') {
      const heading = element.querySelector(':scope > H3')
      const anchor = element.querySelector(':scope > A[href]')
      const list = element.querySelector(':scope > DL')
      const nextFolder = heading?.textContent?.trim() || folder
      if (anchor) {
        out.push({
          title: (anchor.textContent || '').trim() || anchor.getAttribute('href') || '',
          url: anchor.getAttribute('href') || '',
          folder: nextFolder,
        })
      }
      if (list) walk(list, nextFolder, out)
    } else if (element.tagName === 'DL') {
      walk(element, folder, out)
    }
  }
}

/** 支持浏览器导出的 Netscape HTML，以及本应用导出的 JSON。 */
export function parseBookmarkFile(text: string, filename: string): BookmarkEntry[] {
  if (
    /\.json$/i.test(filename) ||
    text.trimStart().startsWith('[') ||
    text.trimStart().startsWith('{')
  ) {
    let parsed: unknown
    try {
      parsed = JSON.parse(text)
    } catch {
      parsed = null
    }
    if (parsed !== null) {
      const rows = Array.isArray(parsed) ? parsed : (parsed as { bookmarks?: unknown }).bookmarks
      if (!Array.isArray(rows)) return []
      return rows
        .filter((row): row is Record<string, unknown> => !!row && typeof row === 'object')
        .map((row) => ({
          title: String(row.title ?? row.name ?? ''),
          url: String(row.url ?? ''),
          folder: String(row.folder ?? row.group ?? ''),
        }))
        .filter((row) => row.title && /^https?:\/\//i.test(row.url))
    }
  }
  const doc = new DOMParser().parseFromString(text, 'text/html')
  const out: BookmarkEntry[] = []
  const root = doc.querySelector('dl')
  walk(root, '', out)
  if (out.length) return out
  for (const anchor of Array.from(doc.querySelectorAll('a[href]'))) {
    const url = anchor.getAttribute('href') || ''
    if (!/^https?:\/\//i.test(url)) continue
    out.push({
      title: (anchor.textContent || url).trim(),
      url,
      folder: '',
    })
  }
  return out
}

function escape(value: string): string {
  return value
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
}

export function toNetscapeHtml(rows: { title: string; url: string; folder: string }[]): string {
  const groups = new Map<string, { title: string; url: string }[]>()
  for (const row of rows) {
    const key = row.folder || ''
    const list = groups.get(key) ?? []
    list.push({ title: row.title, url: row.url })
    groups.set(key, list)
  }
  const body = [...groups.entries()]
    .map(([folder, items]) => {
      const links = items
        .map(
          (item) =>
            `    <DT><A HREF="${escape(item.url)}" ADD_DATE="0">${escape(item.title)}</A>\n`,
        )
        .join('')
      return folder ? `  <DT><H3>${escape(folder)}</H3>\n  <DL><p>\n${links}  </DL><p>\n` : links
    })
    .join('')
  return `<!DOCTYPE NETSCAPE-Bookmark-file-1>\n<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">\n<TITLE>Bookmarks</TITLE>\n<H1>Bookmarks</H1>\n<DL><p>\n${body}</DL><p>\n`
}

export function toBookmarkJson(rows: { title: string; url: string; folder: string }[]): string {
  return JSON.stringify({ bookmarks: rows }, null, 2)
}
