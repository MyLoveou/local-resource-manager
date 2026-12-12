/**
 * 监视导入自动刷新（watch-revision）的轮询预算与状态机。
 *
 * 旧实现固定 3s 常驻轮询：单窗口约 1200 req/h，窗口最小化到后台也照跑。
 * 这里把「下一次该等多久」和「可见/隐藏切换时怎么挂起与恢复」抽成不依赖 DOM 的纯逻辑，
 * 便于单测；hook 只负责把 Vue 生命周期与 `document.visibilityState` 接进来。
 */

/** 可见时的轮询基准间隔（毫秒，20s）。 */
export const WATCH_POLL_INTERVAL_MS = 20_000

/** 抖动上限（毫秒）：多窗口同时打开时错开请求，避免同拍。 */
export const WATCH_POLL_JITTER_MS = 5_000

/**
 * 下一次轮询的延迟；`null` 表示暂停（隐藏/最小化）。
 * @param visible 窗口是否可见（`!document.hidden`）
 * @param random 可注入的随机源，便于测试
 */
export function watchPollDelayMs(
  visible: boolean,
  random: () => number = Math.random,
): number | null {
  if (!visible) return null
  const jitter = Math.min(Math.max(random(), 0), 1) * WATCH_POLL_JITTER_MS
  return WATCH_POLL_INTERVAL_MS + Math.round(jitter)
}

export interface WatchPollerDeps {
  /** 一次 watch-revision 拉取（可 reject，轮询器会继续排下一拍）。 */
  poll: () => Promise<void>
  /** 当前窗口是否可见。 */
  isVisible: () => boolean
  /** 与 `window.setTimeout` 同形，返回 id。 */
  setTimer: (fn: () => void, ms: number) => number
  /** 与 `window.clearTimeout` 同形。 */
  clearTimer: (id: number) => void
  /** 可注入的随机源。 */
  random?: () => number
}

export interface WatchPoller {
  /** 立即拉一次并开始排拍；重复调用幂等。 */
  start: () => void
  /** visibilitychange 时调用：隐藏则挂起，恢复可见则立即补一次再续拍。 */
  onVisibilityChange: () => void
  /** 卸载：停表、丢弃在途结果之后的排拍。 */
  stop: () => void
  /** 当前等待的延迟（毫秒）；`null` = 暂停或无排拍。 */
  currentDelay: () => number | null
}

/** 纯状态机：不碰 DOM，只依赖注入的定时器与可见性读取。 */
export function createWatchPoller(deps: WatchPollerDeps): WatchPoller {
  let timer: number | undefined
  let delay: number | null = null
  let started = false
  let stopped = false
  let inFlight = false

  function clearTimer(): void {
    if (timer !== undefined) {
      deps.clearTimer(timer)
      timer = undefined
    }
    delay = null
  }

  function schedule(): void {
    clearTimer()
    if (stopped) return
    const next = watchPollDelayMs(deps.isVisible(), deps.random)
    if (next === null) return
    delay = next
    timer = deps.setTimer(() => {
      timer = undefined
      delay = null
      void pollOnce().then(schedule)
    }, next)
  }

  async function pollOnce(): Promise<void> {
    if (inFlight) return
    inFlight = true
    try {
      await deps.poll()
    } catch {
      // 拉取失败由调用方静默处理，这里只保证不中断排拍
    } finally {
      inFlight = false
    }
  }

  return {
    start(): void {
      if (started || stopped) return
      started = true
      void pollOnce().then(schedule)
    },
    onVisibilityChange(): void {
      if (stopped || !started) return
      if (!deps.isVisible()) {
        clearTimer()
        return
      }
      void pollOnce().then(schedule)
    },
    stop(): void {
      stopped = true
      clearTimer()
    },
    currentDelay: (): number | null => delay,
  }
}
