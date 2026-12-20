/**
 * 监视导入自动刷新：轮询 watch-revision，修订号变化时软刷新对应类型列表。
 * 挂载在 App 壳（全局生效）。
 *
 * 轮询预算与可见性状态机在 `domain/watchPoll`：可见时 20s（+0–5s 抖动），
 * 隐藏/最小化时暂停，回到前台立即补一次。旧实现固定 3s 常驻
 * （单窗口约 1200 req/h，最小化也照跑）。
 */
import { onMounted, onUnmounted } from 'vue'
import { getWatchRevision } from '@/infrastructure/http/resources'
import { invalidateTags } from '@/infrastructure/http/vocab'
import { useLibraryStore } from '@/application/stores/library'
import { createWatchPoller, type WatchPoller } from '@/domain/watchPoll'
import type { ResourceType } from '@/domain'

export function useWatchAutoRefresh(): void {
  const library = useLibraryStore()
  let poller: WatchPoller | undefined
  let lastRevision: number | null = null

  async function poll(): Promise<void> {
    try {
      const snapshot = await getWatchRevision()
      if (lastRevision !== null && snapshot.revision !== lastRevision && snapshot.type) {
        invalidateTags()
        library.watchBump(snapshot.type as ResourceType)
      }
      lastRevision = snapshot.revision
    } catch {
      // 后端未起/瞬断：静默，等下次轮询
    }
  }

  function onVisibilityChange(): void {
    poller?.onVisibilityChange()
  }

  onMounted(() => {
    poller = createWatchPoller({
      poll,
      isVisible: () => !document.hidden,
      setTimer: (fn, ms) => window.setTimeout(fn, ms),
      clearTimer: (id) => window.clearTimeout(id),
    })
    document.addEventListener('visibilitychange', onVisibilityChange)
    poller.start()
  })

  onUnmounted(() => {
    document.removeEventListener('visibilitychange', onVisibilityChange)
    poller?.stop()
    poller = undefined
  })
}
