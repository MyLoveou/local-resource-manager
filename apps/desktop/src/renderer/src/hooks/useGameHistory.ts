import client from '@/infrastructure/http/client'
import { openResource } from '@/infrastructure/consume/consumeResource'
import type { components } from '@/domain/api-schema'
export type GameLaunch = components['schemas']['GameLaunchSummary']
export const recentGames = async () =>
  (await client.get<GameLaunch[]>('/library/games/recent-launches')).data
export const launchGame = (id: number) => openResource({ id, type: 'game' })
