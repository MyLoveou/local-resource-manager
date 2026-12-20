/** 扫描版 PDF 的后台 OCR：进度横幅的状态与轮询（只在排队/进行中时开定时器）。 */
import { computed, type Ref } from 'vue'
import {
  getNovelOcrTask,
  retryNovelOcrTask,
  type NovelBook,
  type NovelOcrState,
} from '@/infrastructure/http/novels'

const OCR_POLL_INTERVAL_MS = 1200

/**
 * OCR 轮询：轮询失败静默（后台任务本身不受影响，下一跳继续）；
 * 识别完成时回调 reload 重新拉一次正文，让清理/分章结果生效。
 */
export function useNovelOcrPolling(
  book: Ref<NovelBook | null>,
  resourceId: () => number,
  reload: (id: number) => Promise<void>,
) {
  let ocrTimer: number | undefined
  const ocrState = computed<NovelOcrState | null>(() => book.value?.ocr ?? null)
  const ocrPending = computed(() => {
    const state = ocrState.value?.state
    return state === 'queued' || state === 'running'
  })

  function stopOcrPoll(): void {
    if (ocrTimer !== undefined) {
      window.clearInterval(ocrTimer)
      ocrTimer = undefined
    }
  }

  async function pollOcrState(): Promise<void> {
    const id = resourceId()
    const current = book.value?.ocr
    if (
      !Number.isFinite(id) ||
      !current ||
      (current.state !== 'running' && current.state !== 'queued')
    ) {
      stopOcrPoll()
      return
    }
    try {
      const task = await getNovelOcrTask(current.taskId)
      if (book.value?.ocr) {
        book.value.ocr = {
          ...book.value.ocr,
          state: task.state as NovelOcrState['state'],
          done: task.done,
          total: task.total,
          percent: task.percent,
          totalPages: task.totalPages,
          truncated: task.truncated,
          failedPages: task.failedPages,
          cached: task.cached,
          error: task.error,
          retryable: task.retryable,
        }
      }
      if (task.state === 'done') {
        stopOcrPoll()
        await reload(id)
        return
      }
      if (task.state !== 'queued' && task.state !== 'running') stopOcrPoll()
    } catch {
      // 轮询失败不打断阅读，下一次 tick 继续（后台任务本身不受影响）。
    }
  }

  function startOcrPoll(): void {
    if (ocrTimer !== undefined || !ocrPending.value) return
    ocrTimer = window.setInterval(() => void pollOcrState(), OCR_POLL_INTERVAL_MS)
  }

  async function retryOcr(): Promise<void> {
    const current = book.value?.ocr
    if (!current) return
    try {
      const task = await retryNovelOcrTask(current.taskId)
      if (book.value)
        book.value.ocr = { ...current, ...task, state: task.state as NovelOcrState['state'] }
      startOcrPoll()
    } catch {
      // 失败状态由阅读器横幅展示，这里保持静默避免打断。
    }
  }

  return { ocrState, ocrPending, startOcrPoll, stopOcrPoll, retryOcr }
}
