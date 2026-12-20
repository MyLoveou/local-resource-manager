/**
 * 歌词解析：LRC 与 WebVTT，纯函数、无依赖。
 */
export type LyricLine = {
  time: number
  text: string
}

export type LyricsFormat = 'lrc' | 'vtt'

const TIME_TAG = /\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]/g
const VTT_TIME = /^(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{1,3})\s*-->\s*/

function seconds(minutes: string | undefined, secs: string, fraction?: string): number {
  const frac = fraction ? Number(`0.${fraction.padEnd(3, '0').slice(0, 3)}`) : 0
  return Number(minutes ?? 0) * 60 + Number(secs) + frac
}

/** LRC：一行可带多个时间戳；忽略 ar/ti/al/offset 之外的元数据。 */
export function parseLrc(content: string): LyricLine[] {
  const lines: LyricLine[] = []
  let offset = 0
  for (const raw of content.split(/\r?\n/)) {
    const meta = raw.match(/^\[(ar|ti|al|by|offset):(.*)\]$/)
    if (meta) {
      if (meta[1] === 'offset') offset = Number(meta[2].trim()) || 0
      continue
    }
    const times: number[] = []
    TIME_TAG.lastIndex = 0
    let match: RegExpExecArray | null
    while ((match = TIME_TAG.exec(raw)) !== null) {
      times.push(seconds(match[1], match[2], match[3]))
    }
    if (times.length === 0) continue
    const text = raw.replace(TIME_TAG, '').trim()
    if (!text) continue
    for (const time of times) lines.push({ time: Math.max(0, time + offset / 1000), text })
  }
  return lines.sort((a, b) => a.time - b.time)
}

/** VTT：取 `-->` 前的时间与 cue 文本，忽略 NOTE/STYLE 块。 */
export function parseVtt(content: string): LyricLine[] {
  const lines: LyricLine[] = []
  const blocks = content.replace(/^WEBVTT.*$/m, '').split(/\r?\n\s*\r?\n/)
  for (const block of blocks) {
    const rows = block.split(/\r?\n/).filter((row) => row.trim())
    if (rows.length < 2) continue
    const head = rows.find((row) => row.includes('-->'))
    if (!head) continue
    const match = head.match(VTT_TIME)
    if (!match) continue
    const hours = Number(match[1] ?? 0)
    const minutes = Number(match[2])
    const secs = Number(match[3])
    const frac = Number(`0.${match[4].padEnd(3, '0').slice(0, 3)}`)
    const time = hours * 3600 + minutes * 60 + secs + frac
    const text = rows
      .filter((row) => !row.includes('-->') && !/^(NOTE|STYLE|REGION)\b/.test(row))
      .join(' ')
      .replace(/<[^>]+>/g, '')
      .trim()
    if (text) lines.push({ time, text })
  }
  return lines.sort((a, b) => a.time - b.time)
}

export function parseLyrics(content: string, format: LyricsFormat): LyricLine[] {
  return format === 'vtt' ? parseVtt(content) : parseLrc(content)
}

/** 当前播放秒数对应的歌词下标；没有匹配返回 -1。 */
export function activeLyricIndex(lines: LyricLine[], currentSeconds: number): number {
  let index = -1
  for (let i = 0; i < lines.length; i += 1) {
    if (lines[i].time <= currentSeconds + 0.01) index = i
    else break
  }
  return index
}
