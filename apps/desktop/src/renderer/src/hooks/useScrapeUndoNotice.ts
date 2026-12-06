import { t } from '@/i18n'
import { notify } from '@/application/notify'
import { useLibraryStore } from '@/application/stores/library'
import { invalidateResourceCache, invalidateTags } from '@/infrastructure/http'
import { undoScrapedText } from '@/hooks/useScrapeUndo'

/** 刮削成功后挂 30 秒「撤销」按钮；点击后按字段回滚并提示恢复/跳过数量。 */
export function useScrapeUndoNotice(season: () => number | null | undefined) {
  const library = useLibraryStore()
  function refresh(resourceId: number): void {
    invalidateResourceCache(resourceId)
    invalidateTags()
    library.invalidate({ resources: true, categories: true, home: true, tags: true })
  }
  async function undo(resourceId: number): Promise<void> {
    try {
      const { restored, skipped } = await undoScrapedText(resourceId, season())
      refresh(resourceId)
      notify.push({
        level: skipped.length ? 'warning' : 'success',
        title: t('scrapeUndoSummary' /* i18n: 已撤销：恢复 {name1} 个字段，跳过 {name2} 个 */, {
          name1: restored.length,
          name2: skipped.length,
        }),
        description: [...restored, ...skipped].join('、'),
        duration: 6000,
        key: `scrape-undo-done-${resourceId}-${Date.now()}`,
      })
    } catch (err) {
      notify.fromError(err, {
        context: t('undoTextScrape' /* i18n: 撤销上次标题和简介刮削 */),
      })
    }
  }
  function showUndoNotice(resourceId: number, title: string): void {
    notify.push({
      level: 'success',
      title,
      duration: 30000,
      key: `scrape-undo-${resourceId}-${Date.now()}`,
      action: {
        label: t('undoScrapeAction' /* i18n: 撤销 */),
        onClick: () => void undo(resourceId),
      },
    })
  }
  return { showUndoNotice, undo }
}
