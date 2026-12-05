import { onBeforeUnmount, onMounted, ref } from 'vue'
import {
  getGameStats,
  heartbeatGameSession,
  stopGameSession,
  type GameStats,
} from '@/infrastructure/http/gameSessions'

/** 游戏会话统计：加载、30 秒心跳、手动结束。 */
export function useGameStats(resourceId: number) {
  const stats = ref<GameStats | null>(null)
  const stopping = ref(false)
  let timer: ReturnType<typeof setInterval> | null = null

  async function load(): Promise<void> {
    try {
      stats.value = await getGameStats(resourceId)
    } catch {
      stats.value = null
    }
  }

  async function beat(): Promise<void> {
    if (!stats.value?.active) return
    try {
      const session = await heartbeatGameSession(resourceId)
      if (!session.active) await load()
    } catch {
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

  onMounted(() => {
    void load()
    timer = setInterval(() => void beat(), 30_000)
  })
  onBeforeUnmount(() => {
    if (timer) clearInterval(timer)
  })

  return { stats, stopping, stop, load }
}
