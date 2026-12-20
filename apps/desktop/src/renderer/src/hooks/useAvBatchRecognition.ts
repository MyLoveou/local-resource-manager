/**
 * AV 批量番号识别：按 200 分片调用后端本地识别，汇总成功/失败计数与失败原因。
 *
 * 结果同时写入 shellBatch.message（网格上方常驻文本）并弹 toast，
 * 保证失败不是静默的；成功后让 AV 列表与首页失效重取。
 */
import { ref } from 'vue'
import { t } from '@/i18n'
import { AV_BATCH_LIMIT, recognizeAvBatch } from '@/infrastructure/http'
import {
  chunkAvBatchIds,
  formatAvBatchFailureReasons,
  summarizeAvBatchResult,
  type AvBatchFailedItem,
  type AvBatchSummary,
} from '@/domain/avBatch'
import { useSelectionStore } from '@/application/stores/selection'
import { useShellBatchStore } from '@/application/stores/shellBatch'
import { useLibraryStore } from '@/application/stores/library'
import { notify } from '@/application/notify'

export function useAvBatchRecognition() {
  const selection = useSelectionStore()
  const shellBatch = useShellBatchStore()
  const library = useLibraryStore()
  const running = ref(false)

  /**
   * 写入常驻提示。若当前 store 提供统一入口 setMessage（批量失败明细那一版），
   * 它会同时清掉上一次通用批量留下的失败明细，避免我们的提示下面挂着旧原因。
   */
  function setBatchMessage(text: string): void {
    const store = shellBatch as typeof shellBatch & { setMessage?: (value: string) => void }
    if (typeof store.setMessage === 'function') store.setMessage(text)
    else store.message = text
  }

  async function recognizeSelected(): Promise<AvBatchSummary | null> {
    if (running.value || shellBatch.busy) return null
    const ids = [...selection.selectedIds]
    if (ids.length === 0) {
      setBatchMessage(t('noResourcesSelected' /* i18n: 没有选中的资源 */))
      return null
    }
    running.value = true
    shellBatch.busy = true
    setBatchMessage('')
    const merged: { ok: number[]; failed: AvBatchFailedItem[] } = { ok: [], failed: [] }
    try {
      for (const chunk of chunkAvBatchIds(ids, AV_BATCH_LIMIT)) {
        const part = await recognizeAvBatch(chunk)
        merged.ok.push(...part.ok)
        merged.failed.push(...part.failed)
      }
      const summary = summarizeAvBatchResult(merged)
      const detail = formatAvBatchFailureReasons(summary.reasons)
      const base = t('avBatchRecognized' /* i18n: 已识别番号 {ok} 项，失败 {failed} 项 */, {
        ok: summary.ok,
        failed: summary.failed,
      })
      const message = detail
        ? t('avBatchFailureReasons' /* i18n: {base}：{reasons} */, { base, reasons: detail })
        : base
      setBatchMessage(message)
      if (summary.failed === 0) notify.toast.success(base)
      else notify.toast.warning(message)
      library.invalidate({ resources: ['av'], home: true })
      return summary
    } catch (err) {
      const message = t('avBatchRecognizeFailed' /* i18n: 批量识别番号失败 */)
      setBatchMessage(message)
      notify.fromError(err, { context: message })
      return null
    } finally {
      running.value = false
      shellBatch.busy = false
    }
  }

  return { running, recognizeSelected }
}
