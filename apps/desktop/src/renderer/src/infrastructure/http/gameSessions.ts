import client from './client'

export type GameSession = {
  id: number
  resourceId: number
  startedAt: string
  endedAt: string | null
  durationSeconds: number
  currentSeconds: number
  active: boolean
  source: string
}

export type GameStats = {
  totalSeconds: number
  sessionCount: number
  lastPlayedAt: string | null
  lastEndedAt: string | null
  currentSeconds: number
  active: boolean
  sessions: GameSession[]
}

export async function getGameStats(resourceId: number): Promise<GameStats> {
  const { data } = await client.get<GameStats>(`/library/resources/${resourceId}/game-sessions`)
  return data
}

export async function startGameSession(
  resourceId: number,
  source: 'manual' | 'launch' = 'manual',
): Promise<GameSession> {
  const { data } = await client.post<GameSession>(
    `/library/resources/${resourceId}/game-sessions?source=${source}`,
  )
  return data
}

export async function heartbeatGameSession(resourceId: number): Promise<GameSession> {
  const { data } = await client.post<GameSession>(
    `/library/resources/${resourceId}/game-sessions/heartbeat`,
  )
  return data
}

export async function stopGameSession(resourceId: number): Promise<GameSession> {
  const { data } = await client.post<GameSession>(
    `/library/resources/${resourceId}/game-sessions/stop`,
  )
  return data
}
