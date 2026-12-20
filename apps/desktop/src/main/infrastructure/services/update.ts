import { prepareDesktopQuit } from '../desktopBehavior'
import { t } from '../../i18n'
/**
 * 应用更新（electron-updater）：检查 → 下载 → 重启安装。
 * 仅打包态启用；开发态返回 unsupported（联调需同时设置 UPDATE_FEED_URL 与
 * UPDATE_FEED_URL_ALLOW_CUSTOM=1，且地址必须是 https）。
 */
import { app, BrowserWindow, ipcMain } from 'electron'
import { existsSync, readFileSync } from 'fs'
import { dirname, join } from 'path'
import { autoUpdater } from 'electron-updater'
import type { UpdateInfo } from 'electron-updater'
import { log } from '../../log'
import {
  hasSignedPublisher,
  resolveUpdateFeed,
  updateBlockKind,
  type UpdateFeedPolicy,
} from './updatePolicy'
// UNVERIFIED: 真实签名安装包的检查/下载/安装更新全链路（收尾清单 app-update 5.4）未实跑。
export type UpdatePhase =
  | 'idle'
  | 'checking'
  | 'available'
  | 'downloading'
  | 'downloaded'
  | 'up-to-date'
  | 'error'
  | 'unsupported'
export interface UpdateStatus {
  phase: UpdatePhase
  currentVersion: string
  version?: string
  releaseNotes?: string
  percent?: number
  transferred?: number
  total?: number
  bytesPerSecond?: number
  message?: string
}
let status: UpdateStatus = {
  phase: 'idle',
  currentVersion: app.getVersion(),
}
let initialized = false

/** NSIS 安装版会写 installed.marker；绿色版 zip 没有，不自动更新 */
function isInstalledBuild(): boolean {
  return app.isPackaged && existsSync(join(dirname(process.execPath), 'installed.marker'))
}
function unsupportedMessage(): string {
  if (!app.isPackaged) return t('autoUpdateIsSupportedOnlyIn' /* i18n: 仅安装版支持自动更新 */)
  return t('forThePortableVersionDownloadThe' /* i18n: 绿色版请下载新版本手动替换 */)
}
function feedRejectedMessage(): string {
  return t(
    'updateFeedUrlRejected' /* i18n: UPDATE_FEED_URL 已被忽略：仅支持 https 地址，且需同时设置 UPDATE_FEED_URL_ALLOW_CUSTOM=1 */,
  )
}
/** 安装包的 app-update.yml 由 electron-builder 生成；有 publisherName 时校验签名主体 */
function installedPublisherConfigured(): boolean {
  try {
    const config = readFileSync(join(process.resourcesPath, 'app-update.yml'), 'utf8')
    return hasSignedPublisher(config)
  } catch {
    return false
  }
}

interface UpdateBlocker {
  phase: 'unsupported' | 'error'
  message: string
}

let unsignedWarningLogged = false

function updateBlocker(feed: UpdateFeedPolicy): UpdateBlocker | null {
  const installed = isInstalledBuild()
  const kind = updateBlockKind(installed, feed)
  if (kind === 'feed-rejected') {
    return { phase: 'error', message: feedRejectedMessage() }
  }
  if (kind === 'unsupported') {
    return { phase: 'unsupported', message: unsupportedMessage() }
  }
  // 2026-12-19：未签名安装包也启用自动更新（用户明确要求，无证书期间以
  // latest.yml 的 sha512 为完整性依据）。electron-updater 在没有 publisherName
  // 时会跳过 Authenticode 主体校验；仅记录 warning，有 publisherName 时仍校验。
  if (installed && !installedPublisherConfigured() && !unsignedWarningLogged) {
    unsignedWarningLogged = true
    log.warn(
      '[update] publisherName missing: unsigned auto-update enabled without Authenticode verification',
    )
  }
  return null
}
function logRejectedFeed(feed: UpdateFeedPolicy): void {
  if (feed.rejected) {
    log.warn(
      `[update] UPDATE_FEED_URL ignored (${feed.rejected}); require https without credentials and UPDATE_FEED_URL_ALLOW_CUSTOM=1`,
    )
  }
}
function broadcast(): void {
  for (const win of BrowserWindow.getAllWindows()) {
    win.webContents.send('update:status', status)
  }
}
function setStatus(partial: Partial<UpdateStatus>): void {
  status = {
    ...status,
    ...partial,
    currentVersion: app.getVersion(),
  }
  broadcast()
}
function decodeEntities(value: string): string {
  const named: Record<string, string> = {
    amp: '&',
    apos: "'",
    gt: '>',
    hellip: '…',
    lt: '<',
    mdash: '—',
    nbsp: ' ',
    ndash: '–',
    quot: '"',
  }
  return value.replace(/&(#x?[0-9a-f]+|[a-z]+);/gi, (match, entity: string) => {
    const key = entity.toLowerCase()
    if (key.startsWith('#x')) {
      const code = Number.parseInt(key.slice(2), 16)
      return Number.isNaN(code) ? match : String.fromCodePoint(code)
    }
    if (key.startsWith('#')) {
      const code = Number.parseInt(key.slice(1), 10)
      return Number.isNaN(code) ? match : String.fromCodePoint(code)
    }
    return named[key] ?? match
  })
}

/** GitHub Atom feed 的更新说明是 HTML；渲染端只展示纯文本，避免把 <p> 原样显示 */
function htmlToText(value: string): string {
  return decodeEntities(
    value
      .replace(/<br\s*\/?>/gi, '\n')
      .replace(/<\/(?:p|div|h[1-6]|li|tr)>/gi, '\n')
      .replace(/<li[^>]*>/gi, '• ')
      .replace(/<[^>]*>/g, ''),
  )
    .replace(/[ \t]+\n/g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim()
}
function notesText(info: UpdateInfo): string {
  const notes = info.releaseNotes
  if (typeof notes === 'string') return htmlToText(notes)
  if (Array.isArray(notes)) {
    return notes
      .map((item) => {
        const note = htmlToText(item.note ?? '')
        return `${item.version}${note ? `\n${note}` : ''}`
      })
      .join('\n\n')
  }
  return ''
}
function errorMessage(error: unknown): string {
  const message = error instanceof Error ? error.message : ''
  if (message.includes('404'))
    return t('updateReleaseNotFound404' /* i18n: 未找到更新发布（404） */)
  if (/ENOTFOUND|ETIMEDOUT|ECONNREFUSED|net::/i.test(message)) {
    return t('networkUnavailableTryAgainLater' /* i18n: 网络不可用，请稍后重试 */)
  }
  return t('failedToCheckForUpdatesTry' /* i18n: 检查更新失败，请稍后重试 */)
}
export async function checkForUpdates(): Promise<UpdateStatus> {
  const feed = resolveUpdateFeed(process.env)
  const blocker = updateBlocker(feed)
  if (blocker) {
    logRejectedFeed(feed)
    setStatus({ ...blocker })
    return status
  }
  setStatus({
    phase: 'checking',
    message: undefined,
  })
  try {
    await autoUpdater.checkForUpdates()
  } catch (error) {
    log.error('[update] check failed', error)
    setStatus({
      phase: 'error',
      message: errorMessage(error),
    })
  }
  return status
}
export async function downloadUpdate(): Promise<UpdateStatus> {
  if (status.phase !== 'available') return status
  const feed = resolveUpdateFeed(process.env)
  const blocker = updateBlocker(feed)
  if (blocker) {
    logRejectedFeed(feed)
    setStatus({ ...blocker })
    return status
  }
  setStatus({
    phase: 'downloading',
    percent: undefined,
    total: undefined,
    transferred: 0,
    bytesPerSecond: 0,
  })
  try {
    await autoUpdater.downloadUpdate()
  } catch (error) {
    log.error('[update] download failed', error)
    setStatus({
      phase: 'error',
      message: errorMessage(error),
    })
  }
  return status
}
export function installUpdate(): void {
  if (status.phase !== 'downloaded') return
  const blocker = updateBlocker(resolveUpdateFeed(process.env))
  if (blocker) {
    setStatus({ ...blocker })
    return
  }
  log.info('[update] quit and install', status.version)
  prepareDesktopQuit()
  autoUpdater.quitAndInstall(false, true)
}
export function registerUpdateIpc(): void {
  ipcMain.handle('update:get-state', () => status)
  ipcMain.handle('update:check', () => checkForUpdates())
  ipcMain.handle('update:download', () => downloadUpdate())
  ipcMain.handle('update:install', () => installUpdate())
}

/** 打包态启动后自动检查；失败只记录/渲染端展示，不阻塞启动 */
export function initUpdater(): void {
  if (initialized) return
  initialized = true
  const feed = resolveUpdateFeed(process.env)
  const blocker = updateBlocker(feed)
  if (blocker) {
    logRejectedFeed(feed)
    if (blocker.phase === 'error') log.error('[update] auto-update disabled', blocker.message)
    status.phase = blocker.phase
    status.message = blocker.message
    return
  }
  logRejectedFeed(feed)
  autoUpdater.logger = log
  autoUpdater.autoDownload = false
  autoUpdater.autoInstallOnAppQuit = true
  autoUpdater.allowPrerelease = false
  autoUpdater.allowDowngrade = false
  // 注意：verifyUpdateCodeSignature 在 electron-updater 6 里是“自定义校验函数”的 setter，
  // 赋 true 会把内部函数替换成布尔值并在下载时抛错。Windows 默认校验器由 NsisUpdater
  // 自带：只要 app-update.yml 有 publisherName 就会在下载后校验 Authenticode 主体；
  // 上面的 updateBlocker 已保证缺少 publisherName 时不会发起更新。
  if (feed.url) {
    autoUpdater.setFeedURL({
      provider: 'generic',
      url: feed.url,
    })
  }
  autoUpdater.on('checking-for-update', () => {
    setStatus({
      phase: 'checking',
      message: undefined,
      percent: undefined,
      transferred: undefined,
      total: undefined,
      bytesPerSecond: undefined,
    })
  })
  autoUpdater.on('update-available', (info) => {
    setStatus({
      phase: 'available',
      version: info.version,
      releaseNotes: notesText(info),
      message: undefined,
    })
  })
  autoUpdater.on('update-not-available', () => {
    setStatus({
      phase: 'up-to-date',
      version: undefined,
      releaseNotes: undefined,
      percent: undefined,
      transferred: undefined,
      total: undefined,
      bytesPerSecond: undefined,
    })
  })
  autoUpdater.on('download-progress', (progress) => {
    setStatus({
      phase: 'downloading',
      percent:
        progress.total > 0 && Number.isFinite(progress.percent)
          ? Math.round(progress.percent)
          : undefined,
      transferred: progress.transferred,
      total: progress.total,
      bytesPerSecond: Math.round(progress.bytesPerSecond),
    })
  })
  autoUpdater.on('update-downloaded', (info) => {
    setStatus({
      phase: 'downloaded',
      version: info.version,
      percent: 100,
      bytesPerSecond: undefined,
    })
  })
  autoUpdater.on('error', (error) => {
    log.error('[update] error', error)
    setStatus({
      phase: 'error',
      message: errorMessage(error),
    })
  })
  setTimeout(() => {
    void checkForUpdates()
  }, 8000)
}
