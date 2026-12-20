/**
 * 游戏存档备份/恢复任务的纯展示规则：活动判定、进度百分比、终态差分、最近自动备份。
 * HTTP/轮询/timer 在 hooks/useGameSaves.ts；这里不依赖 Vue / DOM。
 */

export type GameBackupJobLike = {
  id: string
  kind: string
  trigger: string
  state: string
  phase: string
  processedFiles: number
  totalFiles: number
  processedBytes: number
  totalBytes: number
  error?: string | null
  cancelRequested: boolean
  createdAt: string
  finishedAt?: string | null
  backup?: string | null
  restoredFiles?: number
  preRestoreBackup?: string | null
}

export const ACTIVE_JOB_STATES: readonly string[] = ['queued', 'running']
export const GAME_BACKUP_KEEP_DEFAULT = 20
export const GAME_BACKUP_KEEP_MIN = 1
export const GAME_BACKUP_KEEP_MAX = 100
export const GAME_BACKUP_INTERVAL_DEFAULT = 30
export const GAME_BACKUP_INTERVAL_MIN = 0
export const GAME_BACKUP_INTERVAL_MAX = 1440

export function isJobActive(job: Pick<GameBackupJobLike, 'state'>): boolean {
  return ACTIVE_JOB_STATES.includes(job.state)
}

export function shouldPollJobs(jobs: readonly Pick<GameBackupJobLike, 'state'>[]): boolean {
  return jobs.some(isJobActive)
}

function clampPercent(value: number): number {
  return Math.min(100, Math.max(0, Math.round(value)))
}

/** 有字节总数按字节，否则按文件数；都没有（扫描/准备阶段）返回 null 表示不确定进度。 */
export function jobProgressPercent(
  job: Pick<GameBackupJobLike, 'processedBytes' | 'totalBytes' | 'processedFiles' | 'totalFiles'>,
): number | null {
  if (job.totalBytes > 0) return clampPercent((job.processedBytes / job.totalBytes) * 100)
  if (job.totalFiles > 0) return clampPercent((job.processedFiles / job.totalFiles) * 100)
  return null
}

/** 上一轮还是活动态、这一轮已到终态的任务（用于一次性 toast 与刷新列表）。 */
export function newlyFinishedJobs<T extends { id: string; state: string }>(
  previous: ReadonlyMap<string, string>,
  current: readonly T[],
): T[] {
  return current.filter((job) => {
    const before = previous.get(job.id)
    return before !== undefined && ACTIVE_JOB_STATES.includes(before) && !isJobActive(job)
  })
}

/** jobs 约定为新→旧（后端倒序）；取最新一条自动备份任务（兼容同秒时间戳）。 */
export function latestAutoBackupJob<T extends { kind: string; createdAt: string }>(
  jobs: readonly T[],
): T | null {
  let latest: T | null = null
  for (const job of jobs) {
    if (job.kind !== 'auto') continue
    if (latest === null || job.createdAt > latest.createdAt) latest = job
  }
  return latest
}

function clampInt(
  value: number | null | undefined,
  fallback: number,
  low: number,
  high: number,
): number {
  if (value == null || !Number.isFinite(value)) return fallback
  return Math.min(high, Math.max(low, Math.trunc(value)))
}

export function clampGameBackupKeep(value: number | null | undefined): number {
  return clampInt(value, GAME_BACKUP_KEEP_DEFAULT, GAME_BACKUP_KEEP_MIN, GAME_BACKUP_KEEP_MAX)
}

export function clampGameBackupInterval(value: number | null | undefined): number {
  return clampInt(
    value,
    GAME_BACKUP_INTERVAL_DEFAULT,
    GAME_BACKUP_INTERVAL_MIN,
    GAME_BACKUP_INTERVAL_MAX,
  )
}

const PHASE_KEYS: Record<string, string> = {
  queued: 'gameBackupJobPhaseQueued',
  scanning: 'gameBackupJobPhaseScanning',
  archiving: 'gameBackupJobPhaseArchiving',
  preparing: 'gameBackupJobPhasePreparing',
  extracting: 'gameBackupJobPhaseExtracting',
  replacing: 'gameBackupJobPhaseReplacing',
  'rolling-back': 'gameBackupJobPhaseRollingBack',
  done: 'gameBackupJobPhaseDone',
}

export function jobPhaseKey(phase: string): string {
  return PHASE_KEYS[phase] ?? 'gameBackupJobPhaseQueued'
}
