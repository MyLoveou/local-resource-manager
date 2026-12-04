import client from '@/infrastructure/http/client'
import { invalidateResourceCache } from '@/infrastructure/http/resources'

export async function appendEpisode(id: number, season: number, episode: number) {
  const files = await window.electron.selectFiles([
    { name: 'Video', extensions: ['mkv', 'mp4', 'avi', 'mov', 'webm', 'ts', 'm2ts', 'wmv'] },
  ])
  if (!files?.[0]) return false
  await client.post(
    '/library/resources/' + id + '/episodes',
    { path: files[0], season, episode },
    { timeout: 0 },
  )
  invalidateResourceCache(id)
  return true
}
export async function removeEpisode(id: number, ep: number) {
  await client.delete('/library/resources/' + id + '/episodes/' + ep)
  invalidateResourceCache(id)
}
