/**
 * 设置端点（/settings）
 */
import client from './client'

export interface SecretState {
  configured: boolean
  hint?: string | null
  envLocked: boolean
}

export interface MikanState {
  baseUrl: string
  envLocked: boolean
}

export interface ProviderCatalogItem {
  id: string
  name: string
  version: string
  apiVersion: number
  description: string
  resourceTypes: string[]
  configKeys: string[]
  builtin: boolean
  enabled: boolean
  status: 'ready' | 'needs_config' | 'disabled'
}

export type ChannelMode = 'embedded' | 'system' | 'command' | 'workbench'

export interface ChannelSetting {
  mode: ChannelMode
  command: string
}

export interface SettingsView {
  scrape: {
    tmdb: SecretState
    bangumi: SecretState
    mikan: MikanState
    providers?: Record<string, boolean>
    providerCatalog?: ProviderCatalogItem[]
  }
  system: {
    dbPath: string
    libraryPath: string
    logDir: string
    downloadDir: string
    backupDir: string
    backendVersion: string
    gameBackupKeep: number
    gameBackupIntervalMinutes: number
    importStorageMode?: 'auto' | 'hardlink' | 'copy'
    libraryAvailable?: boolean
    libraryVolumeSerial?: string | null
  }
  consume: {
    channels: Record<string, ChannelSetting>
  }
  watch: {
    dirs: Record<string, string[]>
    excludes: string[]
    envLocked: boolean
  }
  parse: {
    rules: string[]
    titleWithEp: boolean
    autoCollection: boolean
  }
  network: NetworkSettings
}

export interface NetworkSettings {
  mode: 'system' | 'manual' | 'off'
  proxyUrl: string
  noProxy: string
  envLocked: boolean
}

/** 导出文件里的加密凭证信封（PBKDF2 派生密钥 + Fernet）。 */
export interface EncryptedSecrets {
  format: 'fernet-pbkdf2-sha256'
  version: 1
  iterations: number
  salt: string
  token: string
}

export interface SettingsExport {
  version: number
  exportedAt: string
  providers: Record<string, boolean>
  channels: Record<string, ChannelSetting>
  watchDirs: Record<string, string[]>
  watchExcludes: string[]
  parse: { rules: string[]; titleWithEp: boolean; autoCollection: boolean }
  network: NetworkSettings
  secrets: Record<string, string>
  secretsEncrypted?: EncryptedSecrets | null
}

export interface SettingsImportBody extends Partial<SettingsExport> {
  /** 解开 secretsEncrypted 的口令；不落盘 */
  passphrase?: string
}

export interface ScrapeSettingsPatch {
  tmdbApiKey?: string
  bangumiAccessToken?: string
  mikanBaseUrl?: string
  providers?: Record<string, boolean>
}

export interface BackupResult {
  path: string
}

export interface RestorePrepareResult {
  path: string
  restartRequired: boolean
}

let channelCache: Record<string, ChannelSetting> | null = null
/** 记住消费渠道设置 */
function rememberChannels(view: SettingsView): SettingsView {
  channelCache = view.consume?.channels ?? {}
  return view
}
/**
 * 获取设置
 * @returns SettingsView
 */
export async function getSettings(): Promise<SettingsView> {
  const { data } = await client.get<SettingsView>('/settings')
  return rememberChannels(data)
}

/**
 * 获取消费渠道设置
 * @returns Record<string, ChannelSetting>
 */
export async function getConsumeChannels(): Promise<Record<string, ChannelSetting>> {
  if (channelCache) return channelCache
  const view = await getSettings()
  return view.consume?.channels ?? {}
}
/**
 * 更新刮削设置
 * @param body
 * @returns
 */
export async function patchScrapeSettings(body: ScrapeSettingsPatch): Promise<SettingsView> {
  const { data } = await client.patch<SettingsView>('/settings/scrape', body)
  return data
}

/**
 * 更新消费渠道设置
 * @param body 消费渠道设置
 * @returns SettingsView
 */
export async function patchConsumeSettings(body: {
  channels: Record<string, ChannelSetting>
}): Promise<SettingsView> {
  const { data } = await client.patch<SettingsView>('/settings/consume', body)
  return rememberChannels(data)
}

/**
 * 备份库
 * @returns BackupResult
 */
export async function backupLibrary(): Promise<BackupResult> {
  const { data } = await client.post<BackupResult>('/settings/backup/full', null, {
    timeout: 15 * 60 * 1000,
  })
  return data
}

export async function prepareRestore(path: string): Promise<RestorePrepareResult> {
  const { data } = await client.post<RestorePrepareResult>(
    '/settings/restore/prepare',
    { path },
    { timeout: 15 * 60 * 1000 },
  )
  return data
}

/**
 * 更新系统设置
 */

/** 可写的系统路径字段；backendVersion 等只读字段不属于请求体 */
export type SystemPathPatch = Pick<
  SettingsView['system'],
  'dbPath' | 'libraryPath' | 'logDir' | 'downloadDir' | 'backupDir' | 'importStorageMode'
>

export type GameBackupSettingsPatch = {
  gameBackupKeep?: number
  gameBackupIntervalMinutes?: number
}

export async function patchSystemSettings(
  body: Partial<SystemPathPatch & GameBackupSettingsPatch>,
): Promise<SettingsView> {
  const { data } = await client.patch<SettingsView>('/settings/system', body)
  return data
}

/** 数据目录迁移进度（后端轮询端点） */
export interface RelocateStatus {
  phase: 'idle' | 'preparing' | 'copying' | 'rewriting' | 'done' | 'error'
  copiedBytes: number
  totalBytes: number
  current?: string | null
  message?: string | null
}

export interface RelocateResult {
  dataRoot: string
  dbPath: string
  libraryPath: string
  copiedBytes: number
  releaseToken?: string | null
}

export async function releaseRelocation(releaseToken: string): Promise<void> {
  await client.post('/settings/relocate/release', { releaseToken })
}

/**
 * 迁移数据目录：后端把库与资源复制到空目录并改写路径，重启后生效。
 * 20 GB 级数据在机械盘上可能要几分钟，超时放宽到 60 分钟。
 */
export async function relocateData(targetDir: string): Promise<RelocateResult> {
  const { data } = await client.post<RelocateResult>(
    '/settings/relocate',
    { targetDir },
    { timeout: 60 * 60 * 1000 },
  )
  return data
}

export async function getRelocateStatus(): Promise<RelocateStatus> {
  const { data } = await client.get<RelocateStatus>('/settings/relocate/status', {
    timeout: 5000,
  })
  return data
}

/**
 * 更新监视目录设置（保存后后端即时重配监视器）
 * @param body 监视目录
 * @returns SettingsView
 */
export async function patchWatchSettings(body: {
  dirs: Record<string, string[]>
  excludes?: string[]
}): Promise<SettingsView> {
  const { data } = await client.patch<SettingsView>('/settings/watch', body)
  return data
}

export async function patchNetworkSettings(body: {
  mode?: NetworkSettings['mode']
  proxyUrl?: string
  noProxy?: string
}): Promise<SettingsView> {
  const { data } = await client.patch<SettingsView>('/settings/network', body)
  return data
}

export async function exportSettings(): Promise<SettingsExport> {
  // 默认导出不含凭证（后端不再把 secrets 填进来）
  const { data } = await client.get<SettingsExport>('/settings/export')
  return data
}

/** 显式导出凭证：口令在请求体里发给本机后端，用于加密凭证信封。 */
export async function exportSettingsWithPassphrase(passphrase: string): Promise<SettingsExport> {
  const { data } = await client.post<SettingsExport>(
    '/settings/export',
    { passphrase },
    { timeout: 60000 },
  )
  return data
}

export async function importSettings(body: SettingsImportBody): Promise<SettingsView> {
  const { data } = await client.post<SettingsView>('/settings/import', body)
  return rememberChannels(data)
}

/**
 * 更新视频文件名解析规则（每行一条正则，命名组 title/author/bv/ep/date）
 * @param body 规则列表
 * @returns SettingsView
 */
export async function patchParseSettings(body: {
  rules?: string[]
  titleWithEp?: boolean
  autoCollection?: boolean
}): Promise<SettingsView> {
  const { data } = await client.patch<SettingsView>('/settings/parse', body)
  return data
}
