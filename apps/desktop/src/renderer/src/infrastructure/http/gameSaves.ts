import client from './client'

export type GameLaunch = {
  label: string
  path: string
  args: string
}

export type GameConfig = {
  resourceId: number
  savePaths: string[]
  launchArgs: string
  workingDirectory: string
  launches: GameLaunch[]
  engine: string
  engineLabel: string
  autoBackup: boolean
}

export type GameConfigInput = {
  savePaths: string[]
  launchArgs: string
  workingDirectory: string
  launches: GameLaunch[]
  engine: string
  engineLabel: string
  autoBackup: boolean
}

export type GameSavePathSuggestion = {
  path: string
  exists: boolean
  label: string
}

export type GameDetection = {
  resourceId: number
  root: string
  engine: string
  engineLabel: string
  confidence: number
  evidence: string[]
  savePaths: GameSavePathSuggestion[]
  launchCandidates: GameLaunch[]
  workingDirectory: string
  notes: string[]
}

export type GameRestoreResult = {
  backup: string
  restoredFiles: number
  preRestoreBackup: string | null
}

export type GameSaveBackup = {
  name: string
  path: string
  size: number
  createdAt: string
}

export type GameSaveBackupList = {
  directory: string
  items: GameSaveBackup[]
}

export type GameLaunchResult = {
  pid: number
  path: string
  backup: string | null
  backupError?: string | null
}

export type GameBackupJobState = 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled'
export type GameBackupJobKind = 'backup' | 'restore' | 'auto'
export type GameBackupJobTrigger = 'manual' | 'exit' | 'interval'

export type GameBackupJob = {
  id: string
  resourceId: number
  kind: GameBackupJobKind
  trigger: GameBackupJobTrigger
  state: GameBackupJobState
  phase: string
  processedFiles: number
  totalFiles: number
  processedBytes: number
  totalBytes: number
  error: string | null
  cancelRequested: boolean
  createdAt: string
  startedAt?: string | null
  finishedAt?: string | null
  backup?: string | null
  restoredFiles: number
  preRestoreBackup?: string | null
}

export type GameBackupJobList = {
  items: GameBackupJob[]
}

export async function getGameConfig(resourceId: number): Promise<GameConfig> {
  const { data } = await client.get<GameConfig>(`/library/resources/${resourceId}/game-config`)
  return data
}

export async function putGameConfig(
  resourceId: number,
  body: GameConfigInput,
): Promise<GameConfig> {
  const { data } = await client.put<GameConfig>(
    `/library/resources/${resourceId}/game-config`,
    body,
  )
  return data
}

export async function listGameSaves(resourceId: number): Promise<GameSaveBackupList> {
  const { data } = await client.get<GameSaveBackupList>(
    `/library/resources/${resourceId}/game-saves`,
  )
  return data
}

export async function backupGameSaves(resourceId: number): Promise<GameSaveBackup> {
  const { data } = await client.post<GameSaveBackup>(
    `/library/resources/${resourceId}/game-saves/backup`,
  )
  return data
}

export async function launchGame(resourceId: number): Promise<GameLaunchResult> {
  const { data } = await client.post<GameLaunchResult>(
    `/library/resources/${resourceId}/game-config/launch`,
  )
  return data
}

export async function detectGame(resourceId: number): Promise<GameDetection> {
  const { data } = await client.get<GameDetection>(
    `/library/resources/${resourceId}/game-config/detect`,
  )
  return data
}

export async function restoreGameSave(
  resourceId: number,
  name: string,
): Promise<GameRestoreResult> {
  const { data } = await client.post<GameRestoreResult>(
    `/library/resources/${resourceId}/game-saves/${encodeURIComponent(name)}/restore`,
  )
  return data
}

export async function deleteGameSave(resourceId: number, name: string): Promise<void> {
  await client.delete(`/library/resources/${resourceId}/game-saves/${encodeURIComponent(name)}`)
}

export async function startGameBackupJob(resourceId: number): Promise<GameBackupJob> {
  const { data } = await client.post<GameBackupJob>(
    `/library/resources/${resourceId}/game-saves/backup-jobs`,
  )
  return data
}

export async function startGameRestoreJob(
  resourceId: number,
  name: string,
): Promise<GameBackupJob> {
  const { data } = await client.post<GameBackupJob>(
    `/library/resources/${resourceId}/game-saves/${encodeURIComponent(name)}/restore-jobs`,
  )
  return data
}

export async function listGameBackupJobs(resourceId: number): Promise<GameBackupJob[]> {
  const { data } = await client.get<GameBackupJobList>(
    `/library/resources/${resourceId}/game-backup-jobs`,
  )
  return data.items
}

export async function cancelGameBackupJob(
  resourceId: number,
  jobId: string,
): Promise<GameBackupJob> {
  const { data } = await client.post<GameBackupJob>(
    `/library/resources/${resourceId}/game-backup-jobs/${encodeURIComponent(jobId)}/cancel`,
  )
  return data
}
