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
}

export type GameConfigInput = {
  savePaths: string[]
  launchArgs: string
  workingDirectory: string
  launches: GameLaunch[]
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
