/** 歌词：读取音频同目录的 .lrc/.vtt。 */
import axios from 'axios'
import client from './client'

export type LyricsFormat = 'lrc' | 'vtt'

export interface LyricsPayload {
  format: LyricsFormat
  content: string
  source?: 'file' | 'embedded'
}

export async function getLyrics(resourceId: number): Promise<LyricsPayload | null> {
  try {
    const { data } = await client.get<LyricsPayload>(`/library/resources/${resourceId}/lyrics`)
    return data
  } catch (error) {
    if (axios.isAxiosError(error) && error.response?.status === 404) return null
    throw error
  }
}
