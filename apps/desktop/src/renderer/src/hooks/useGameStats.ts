import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  getGameStats,
  heartbeatGameSession,
  startGameSession,
  stopGameSession,
  type GameStats,
} from '@/infrastructure/http/gameSessions'

/** 游戏会话统计：加载、30 秒心跳、每秒刷新进行中时长、手动开始/结束。 */
export function useGameStats(resourceId: number) {
  const stats = ref<GameStats | null>(null)
  const stopping = ref(false)
  const starting = ref(false)
  const now = ref(Date.now())
  let beatTimer: ReturnType<typeof setInterval> | null = null
  let tickTimer: ReturnType<typeof setInterval> | null = null

  async function load(): Promise<void> {
    try {
      stats.value = await getGameStats(resourceId)
      now.value = Date.now()
    } catch {
      stats.value = null
    }
  }

  async function beat(): Promise<void> {
    if (!stats.value?.active) return
    try {
      const session = await heartbeatGameSession(resourceId)
      if (!session.active) await load()
      else now.value = Date.now()
    } catch {
      await load()
    }
  }

  async function start(): Promise<void> {
    if (starting.value) return
    starting.value = true
    try {
      await startGameSession(resourceId)
    } finally {
      starting.value = false
      await load()
    }
  }

  async function stop(): Promise<void> {
    if (stopping.value) return
    stopping.value = true
    try {
      await stopGameSession(resourceId)
    } catch {
      // 已被自动结束：直接刷新
    } finally {
      stopping.value = false
      await load()
    }
  }

  const currentSeconds = computed(() => {
    const value = stats.value
    if (!value?.active) return 0
    const active = value.sessions.find((item) => item.active)
    if (!active) return value.currentSeconds
    const started = new Date(active.startedAt).getTime()
    if (!Number.isFinite(started)) return value.currentSeconds
    return Math.max(value.currentSeconds, Math.floor((now.value - started) / 1000))
  })

  onMounted(() => {
    void load()
    beatTimer = setInterval(() => void beat(), 30_000)
    tickTimer = setInterval(() => {
      if (stats.value?.active) now.value = Date.now()
    }, 1_000)
  })
  onBeforeUnmount(() => {
    if (beatTimer) clearInterval(beatTimer)
    if (tickTimer) clearInterval(tickTimer)
  })

  return { stats, stopping, starting, currentSeconds, start, stop, load }
}
