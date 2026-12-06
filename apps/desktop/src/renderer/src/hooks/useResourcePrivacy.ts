import { ref, type Ref } from 'vue'
import { useRouter } from 'vue-router'
import { notify } from '@/application/notify'
import { useLibraryStore } from '@/application/stores/library'
import { usePrivacy } from '@/hooks/usePrivacy'
import { batchResources } from '@/infrastructure/http'
import { t } from '@/i18n'
import type { CaptureInfoPanelSelection } from './useInfoPanelSelection'
import type { Resource } from '@/domain'

/**
 * 隐私库的移入/移出：独立成 hook，避免 InfoPanel 操作文件继续膨胀。
 */
export function useResourcePrivacy(
  resource: Ref<Resource | null>,
  captureSelection: CaptureInfoPanelSelection,
) {
  const library = useLibraryStore()
  const privacy = usePrivacy()
  const router = useRouter()
  const privateBusy = ref(false)

  async function togglePrivate(): Promise<void> {
    const target = captureSelection()
    const row = resource.value
    if (!target || !row || row.type === 'work_directory' || row.status === 'trashed') return
    const hiding = !row.private
    if (hiding) {
      if (!privacy.configured) await privacy.refresh()
      if (!privacy.configured) {
        await router.push('/vault')
        return
      }
    }
    privateBusy.value = true
    try {
      const result = await batchResources(hiding ? 'hide' : 'unhide', [target.id])
      if (result.failed.length > 0) {
        notify.toast.error(t('privacyRequestFailed' /* i18n: 操作失败，请稍后重试。 */))
        return
      }
      notify.toast.success(
        hiding ? t('privacyHideAction' /* i18n: 移入隐私库 */) : t('unhide' /* i18n: 取消隐藏 */),
      )
      if (target.isCurrent()) resource.value = null
      library.invalidate({ resources: [row.type], home: true })
    } catch (error) {
      notify.fromError(error, {
        context: t('privacyRequestFailed' /* i18n: 操作失败，请稍后重试。 */),
      })
    } finally {
      privateBusy.value = false
    }
  }

  return { privateBusy, togglePrivate }
}
