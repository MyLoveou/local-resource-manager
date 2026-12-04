import client from '@/infrastructure/http/client'
import { invalidateResourceCache } from '@/infrastructure/http/resources'

const VIDEO_FILTER = {
  name: 'Video',
  extensions: ['mkv', 'mp4', 'avi', 'mov', 'webm', 'ts', 'm2ts', 'wmv'],
}

export async function appendEpisode(id: number, season: number, episode: number) {
  const files = await window.electron.selectFiles([VIDEO_FILTER])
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
/** 改季/改集号；集号冲突时后端返回 409 */
export async function updateEpisode(id: number, ep: number, season: number, episode: number) {
  await client.patch('/library/resources/' + id + '/episodes/' + ep, { season, episode })
  invalidateResourceCache(id)
}
/** 选择新视频替换该集文件并复制入库；返回 false 表示用户取消选择 */
export async function replaceEpisode(id: number, ep: number) {
  const files = await window.electron.selectFiles([VIDEO_FILTER])
  if (!files?.[0]) return false
  await client.post(
    '/library/resources/' + id + '/episodes/' + ep + '/replace',
    { path: files[0] },
    { timeout: 0 },
  )
  invalidateResourceCache(id)
  return true
}
