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
/** 把一集转为特典：保留文件与集封面，清除字幕关联；有备选版本时后端 409 */
export async function moveEpisodeToExtra(id: number, ep: number) {
  await client.post('/library/resources/' + id + '/episodes/to-extra', { ids: [ep] })
  invalidateResourceCache(id)
}
/** 改季/改集号；集号冲突时后端返回 409 */
export async function updateEpisode(id: number, ep: number, season: number, episode: number) {
  await client.patch('/library/resources/' + id + '/episodes/' + ep, { season, episode })
  invalidateResourceCache(id)
}
/** 批量改季/集号；items 只传有变化的集 */
export async function updateEpisodeBatch(
  id: number,
  items: { id: number; season: number; episode: number }[],
) {
  await client.post('/library/resources/' + id + '/episodes/batch', { items })
  invalidateResourceCache(id)
}
/** 设置该集字幕组；空串清除覆盖 */
export async function updateEpisodeGroup(id: number, ep: number, subtitleGroup: string) {
  await client.patch('/library/resources/' + id + '/episodes/' + ep, {
    subtitle_group: subtitleGroup,
  })
  invalidateResourceCache(id)
}
/** 按「标题 SxxEyy」规范重命名该季库内视频文件；返回重命名数量 */
export async function renameEpisodeFiles(id: number, season: number) {
  const { data } = await client.post<{ renamed: number }>(
    '/library/resources/' + id + '/episodes/rename-files',
    { season },
    { timeout: 0 },
  )
  invalidateResourceCache(id)
  return data.renamed
}
/** 选择视频追加为特典；返回 false 表示取消选择 */
export async function appendExtra(id: number) {
  const files = await window.electron.selectFiles([VIDEO_FILTER])
  if (!files?.[0]) return false
  await client.post('/library/resources/' + id + '/extras', { path: files[0] }, { timeout: 0 })
  invalidateResourceCache(id)
  return true
}
export async function removeExtra(id: number, extraId: number) {
  await client.delete('/library/resources/' + id + '/extras/' + extraId)
  invalidateResourceCache(id)
}
/** 修改特典标题/排序 */
export async function updateExtra(
  id: number,
  extraId: number,
  patch: { title?: string; sort_index?: number },
) {
  await client.patch('/library/resources/' + id + '/extras/' + extraId, patch)
  invalidateResourceCache(id)
}
/** 批量把剧集转为特典 */
export async function moveEpisodesToExtra(id: number, episodeIds: number[]) {
  await client.post('/library/resources/' + id + '/episodes/to-extra', { ids: episodeIds })
  invalidateResourceCache(id)
}
/** 合并两季：只移动剧集归属，不动文件 */
export async function mergeSeasons(id: number, source: number, target: number) {
  await client.post('/library/resources/' + id + '/seasons/merge', { source, target })
  invalidateResourceCache(id)
}
/** 从某集起拆分到目标季；目标季不存在时后端自动建 */
export async function splitSeason(id: number, season: number, fromEpisode: number, target: number) {
  await client.post('/library/resources/' + id + '/seasons/split', {
    season,
    from_episode: fromEpisode,
    target,
  })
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
