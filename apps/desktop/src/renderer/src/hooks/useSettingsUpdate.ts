/** 设置弹窗「更新」面板的状态与动作：版本状态文案、检查更新与打开下载页。 */
import { computed } from 'vue'
import { notify } from '@/application/notify'
import { formatBytes, formatDuration } from '@/domain/format'
import { useUpdateStore } from '@/application/stores/update'
import { t } from '@/i18n'

export function useSettingsUpdate() {
  const update = useUpdateStore()
  const updatePhaseLabel = computed(() => {
    const status = update.status
    switch (status.phase) {
      case 'idle':
        return t('notChecked' /* i18n: 未检查 */)
      case 'checking':
        return t('checking' /* i18n: 检查中… */)
      case 'available':
        return t('newVersionName1Available' /* i18n: 发现新版本 {name1} */, {
          name1: status.version ?? '',
        })
      case 'downloading':
        return status.percent == null
          ? t('downloading' /* i18n: 正在下载 */)
          : t('downloadingName1' /* i18n: 下载中 {name1}% */, { name1: status.percent })
      case 'downloaded':
        return t('downloadedWaitingRestartToInstall' /* i18n: 已下载，待重启安装 */)
      case 'up-to-date':
        return t('alreadyUpToDate' /* i18n: 已是最新版本 */)
      case 'error':
        return status.message || t('updateFailed' /* i18n: 更新失败 */)
      case 'unsupported':
        return status.message || t('autoUpdateIsSupportedOnlyIn' /* i18n: 仅安装版支持自动更新 */)
      default:
        return status.phase
    }
  })
  const RELEASE_PAGE = 'https://github.com/MyLoveou/local-resource-manager/releases/latest'
  const updateProgressDetail = computed(() => {
    const { transferred, total, bytesPerSecond } = update.status
    if (!transferred) return t('connecting' /* i18n: 连接中… */)
    const parts = [`${formatBytes(transferred)}${total ? ` / ${formatBytes(total)}` : ''}`]
    if (bytesPerSecond && bytesPerSecond > 0) {
      parts.push(`${formatBytes(bytesPerSecond)}/s`)
      if (total && total > transferred) {
        parts.push(
          t('aboutName1Left' /* i18n: 剩余约 {name1} */, {
            name1: formatDuration((total - transferred) / bytesPerSecond),
          }),
        )
      }
    }
    return parts.join(' · ')
  })
  const showManualDownload = computed(() =>
    ['available', 'downloading', 'error', 'unsupported'].includes(update.status.phase),
  )
  async function checkUpdate(): Promise<void> {
    try {
      await update.check()
      if (update.status.phase === 'unsupported') {
        notify.toast.warning(
          update.status.message ||
            t('thisVersionDoesNotSupportAutomatic' /* i18n: 当前版本不支持自动更新，请手动下载 */),
        )
      }
    } catch (error) {
      notify.fromError(error, {
        context: t('checkForUpdates' /* i18n: 检查更新 */),
      })
    }
  }
  async function openReleasePage(): Promise<void> {
    const api = window.electron
    if (!api?.openExternal) {
      notify.toast.error(t('openingABrowserIsNotSupported' /* i18n: 当前环境不支持打开浏览器 */))
      return
    }
    const result = await api.openExternal(RELEASE_PAGE)
    if (!result.ok) notify.toast.error(result.message)
  }
  void update.init()

  return {
    update,
    updatePhaseLabel,
    updateProgressDetail,
    showManualDownload,
    checkUpdate,
    openReleasePage,
  }
}
