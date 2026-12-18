/**
 * 后端健康检查：首轮快速探测 + 指数退避。
 * 纯 Node 实现（不 import electron），便于单测退避序列与真实 HTTP 探测。
 */
import http from 'node:http'
import type { ClientRequest } from 'node:http'

/** 首次探测失败后等待多久再试（旧实现固定 300ms 起步） */
export const HEALTH_INITIAL_INTERVAL_MS = 100
/** 每次重试的等待 = 上一次等待 × 2，封顶 maxIntervalMs */
export const HEALTH_BACKOFF_FACTOR = 2
/** 单次请求的超时下限；太短会在后端繁忙时把正常请求误杀 */
const MIN_REQUEST_TIMEOUT_MS = 1000

export interface HealthOptions {
  /** 总等待上限（ms） */
  timeoutMs: number
  /** 第一次探测失败后的等待（ms），默认 100 */
  initialIntervalMs?: number
  /** 退避上限 / 稳定轮询间隔（ms） */
  maxIntervalMs: number
  /** 超时错误文案（由调用方按当前语言提供） */
  timeoutMessage?: string
  /** 取消启动（例如应用退出）时立即停止轮询 */
  signal?: AbortSignal
}

/**
 * 第 attempt 次重试前等待的毫秒数（attempt 从 0 开始）。
 * 100 → 200 → 300 → 300…（默认 initial=100、max=300）
 */
export function healthRetryDelay(
  attempt: number,
  initialIntervalMs: number = HEALTH_INITIAL_INTERVAL_MS,
  maxIntervalMs = 300,
): number {
  const initial = Math.max(
    1,
    Math.floor(Number.isFinite(initialIntervalMs) ? initialIntervalMs : HEALTH_INITIAL_INTERVAL_MS),
  )
  const max = Math.max(
    initial,
    Math.floor(Number.isFinite(maxIntervalMs) ? maxIntervalMs : initial),
  )
  const exponent = Number.isFinite(attempt) ? Math.min(Math.max(0, Math.floor(attempt)), 30) : 0
  return Math.min(max, initial * HEALTH_BACKOFF_FACTOR ** exponent)
}

/**
 * 轮询健康检查：200 resolve；网络错误 / 非 200 退避重试；超时 reject。
 */
export function waitForHealth(url: string, options: HealthOptions): Promise<void> {
  const timeoutMs = Math.max(0, options.timeoutMs)
  const initialInterval = Math.max(
    1,
    Math.floor(
      Number.isFinite(options.initialIntervalMs)
        ? (options.initialIntervalMs as number)
        : HEALTH_INITIAL_INTERVAL_MS,
    ),
  )
  const maxInterval = Math.max(
    initialInterval,
    Math.floor(Number.isFinite(options.maxIntervalMs) ? options.maxIntervalMs : 300),
  )
  const timeoutMessage = options.timeoutMessage ?? 'backend health check timed out'
  const signal = options.signal
  return new Promise((resolve, reject) => {
    const startedAt = Date.now()
    let settled = false
    let retries = 0
    let retryTimer: NodeJS.Timeout | undefined
    let activeRequest: ClientRequest | undefined
    const finish = (error?: Error): void => {
      if (settled) return
      settled = true
      clearTimeout(overallTimer)
      if (retryTimer) clearTimeout(retryTimer)
      signal?.removeEventListener('abort', abortListener)
      activeRequest?.destroy()
      if (error) reject(error)
      else resolve()
    }
    function abortListener(): void {
      finish(new Error('backend startup cancelled'))
    }
    const overallTimer = setTimeout(() => finish(new Error(timeoutMessage)), timeoutMs)
    if (signal?.aborted) {
      finish(new Error('backend startup cancelled'))
      return
    }
    signal?.addEventListener('abort', abortListener, { once: true })
    const scheduleRetry = (): void => {
      if (settled) return
      let delay = healthRetryDelay(retries, initialInterval, maxInterval)
      retries += 1
      const remaining = timeoutMs - (Date.now() - startedAt)
      if (remaining <= 0) {
        finish(new Error(timeoutMessage))
        return
      }
      if (delay > remaining) delay = remaining
      retryTimer = setTimeout(attempt, delay)
    }
    const attempt = (): void => {
      if (settled) return
      let attemptDone = false
      const attemptFailed = (): void => {
        if (attemptDone || settled) return
        attemptDone = true
        scheduleRetry()
      }
      const request = http.get(url, (response) => {
        response.resume()
        if (attemptDone || settled) return
        if (response.statusCode === 200) {
          attemptDone = true
          finish()
        } else {
          attemptFailed()
        }
      })
      activeRequest = request
      request.on('error', attemptFailed)
      request.setTimeout(Math.max(maxInterval, MIN_REQUEST_TIMEOUT_MS), () => {
        attemptFailed()
        request.destroy()
      })
    }
    attempt()
  })
}
