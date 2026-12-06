import { t } from '@/i18n'
/**
 * 璧勬簮鎵撳紑鍛戒护锛氶〉闈㈠彧浼犺祫婧愪笌鎾斁涓婁笅鏂囷紝娓犻亾/绫诲瀷/鎾斁鍣ㄥ湪杩欓噷缁熶竴鍒嗗彂銆? * 杩欎笉鏄暟鎹け鏁堝箍鎾紱鎵撳紑鏄湁璋冪敤鏂圭殑鍛戒护锛屼笉鑳藉叏灞€骞挎挱銆? */
import { notify } from '@/application/notify'
import type { AudioPlayerPager } from '@/application/stores/audioPlayer'
import type { ImageViewerPager } from '@/application/stores/imageViewer'
import {
  consumeKindOf,
  FILE_ROLE,
  MODEL_PREVIEW_EXTENSIONS,
  type Resource,
  type ResourceType,
} from '@/domain'
import { getResource } from '@/infrastructure/http'
import { startGameSession } from '@/infrastructure/http/gameSessions'
import { postConsumption } from '@/infrastructure/http/workbench'
import { getConsumeChannels, type ChannelMode } from '@/infrastructure/http/settings'
import {
  launchOrPrimaryPath,
  openAny,
  openLaunchOrPrimary,
} from '@/infrastructure/shell/openLibraryFile'
import { PlayerByConsume } from './players'
const DEFAULT_MODE: Record<ResourceType, ChannelMode> = {
  image: 'embedded',
  video: 'embedded',
  movie: 'embedded',
  anime: 'embedded',
  av: 'embedded',
  audio: 'embedded',
  model: 'embedded',
  novel: 'embedded',
  comic: 'embedded',
  game: 'system',
  work_directory: 'workbench',
}
export type OpenableResource = Pick<Resource, 'id' | 'type'>
export type ResourceOpenOptions = {
  /** 鏌ョ湅鍣?鎾斁鍣ㄥ彲鍓嶅悗鍒囨崲鐨?ID 鍒楄〃锛涗笉浼犲垯鍙墦寮€褰撳墠椤?*/
  playlist?: number[]
  /** 瑙嗛鍒嗛泦锛氭墦寮€鎸囧畾鏂囦欢 */
  fileId?: number | null
  /** 鍥剧墖鏌ョ湅鍣?闊抽鎾斁鍣ㄧ殑缈婚〉鍣?*/
  pager?: ImageViewerPager | AudioPlayerPager | null
}
function fail(description: string, offerSettings = false): void {
  notify.push({
    level: 'error',
    title: t('cannotOpen' /* i18n: 无法打开 */),
    description,
    action: offerSettings
      ? {
          label: t('configureOpenWith' /* i18n: 配置打开方式 */),
          onClick: () =>
            window.dispatchEvent(
              new CustomEvent('sm:open-settings', {
                detail: 'consume',
              }),
            ),
        }
      : undefined,
  })
}
export async function openResource(
  item: OpenableResource,
  options: ResourceOpenOptions = {},
): Promise<boolean> {
  const opened = await dispatchResource(item, options)
  if (opened && item.type === 'game' && item.id != null) {
    await postConsumption(item.id, 'game-launch').catch(() => undefined)
  }
  return opened
}

async function dispatchResource(
  item: OpenableResource,
  options: ResourceOpenOptions,
): Promise<boolean> {
  if (item.id == null) return false
  const row = await getResource(item.id)
  if (row.id == null) return false
  const channels = await getConsumeChannels()
  const configured = channels[row.type]
  const mode = configured?.mode ?? DEFAULT_MODE[row.type]
  const command = configured?.command ?? ''
  const kind = consumeKindOf(row.type)
  const playlist = options.playlist?.length ? options.playlist : [row.id]
  // 系列必须带具体集；只拿到作品卡时给出可执行提示，而不是静默失败。
  const seriesNeedsFile = kind === 'overlay-series' && options.fileId == null
  // 灏忚/婕敾璧板唴缃槄璇诲櫒锛氫笉渚濊禆 PlayByConsume 鏄犲皠锛屽厛浜?kinds 鍒ょ┖澶勭悊
  if (mode === 'embedded' && (row.type === 'novel' || row.type === 'comic') && row.id != null) {
    window.location.hash = row.type === 'novel' ? `#/read/${row.id}` : `#/read/comic/${row.id}`
    return true
  }
  if (mode === 'embedded' && (kind == null || seriesNeedsFile)) {
    if (seriesNeedsFile) fail(t('pleaseSelectAnEpisodeToPlay' /* i18n: 请从选集里选择一集播放 */))
    return false
  }
  if (row.type !== 'game') void postConsumption(row.id, mode).catch(() => undefined)
  if (mode === 'workbench') {
    // 工作目录：交给系统文件管理器打开，失败时给出错误并保留设置入口。
    const message = await openAny(row)
    if (message) fail(message || t('failedToOpenWorkDirectory' /* i18n: 打开工作目录失败 */), true)
    return !message
  }
  if (mode === 'command') {
    const path = launchOrPrimaryPath(row)
    if (!path) {
      fail(t('fileNotFound' /* i18n: 找不到文件 */))
      return false
    }
    if (!command.includes('{path}')) {
      fail(t('commandMustIncludePath' /* i18n: 命令须包含 {path} */), true)
      return false
    }
    const api = window.electron
    if (!api?.runCommand) {
      fail(t('cannotRunCommandsInThisEnvironment' /* i18n: 当前环境不能执行命令 */))
      return false
    }
    const result = await api.runCommand({
      template: command,
      path,
    })
    if (!result.ok) fail(result.message || t('commandNotFound' /* i18n: 找不到命令 */), true)
    return result.ok
  }
  if (mode === 'system') {
    const message = await openAny(row)
    if (!message && row.type === 'game')
      void startGameSession(row.id, 'launch').catch(() => undefined)
    if (message) fail(message)
    return !message
  }
  if (kind == null || seriesNeedsFile) return false
  if (kind === 'shell-open') {
    const message = await openAny(row)
    if (!message && row.type === 'game')
      void startGameSession(row.id, 'launch').catch(() => undefined)
    if (message) fail(message)
    return !message
  }
  if (options.pager && (kind === 'overlay-image' || kind === 'overlay-audio')) {
    PlayerByConsume[kind].bindPager?.(options.pager)
  }
  if (kind === 'overlay-model') {
    const format = (
      row.files?.find((file) => file.role === FILE_ROLE.PRIMARY)?.format ?? ''
    ).toLowerCase()
    if ((MODEL_PREVIEW_EXTENSIONS as readonly string[]).includes(format)) {
      PlayerByConsume[kind].open(row.id, playlist, options.fileId)
      return true
    }
    const message = await openLaunchOrPrimary(row)
    if (message) fail(message)
    return !message
  }
  PlayerByConsume[kind].open(row.id, playlist, options.fileId)
  return true
}
