/** 设置导入导出：文件选择、下载与错误提示。 */
import { ref, type Ref } from 'vue'
import { notify } from '@/application/notify'
import { t } from '@/i18n'
import type { SettingsView } from '@/infrastructure/http/settings'
import { downloadSettingsExport, uploadSettingsImport } from './useSettingsSave'

export type { SettingsView }

export function useSettingsTransfer(onImported: (view: SettingsView) => void): {
  exporting: Ref<boolean>
  importing: Ref<boolean>
  importInput: Ref<HTMLInputElement | null>
  doExport: () => Promise<void>
  pickImport: () => void
  onImportFile: (event: Event) => Promise<void>
} {
  const exporting = ref(false)
  const importing = ref(false)
  const importInput = ref<HTMLInputElement | null>(null)

  async function doExport(): Promise<void> {
    exporting.value = true
    try {
      const data = await downloadSettingsExport()
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      const stamp = new Date().toISOString().slice(0, 10)
      link.href = url
      link.download = `settings-${stamp}.json`
      link.click()
      URL.revokeObjectURL(url)
      notify.toast.success(t('settingsExported' /* i18n: 设置已导出 */))
    } catch (error) {
      notify.fromError(error, { context: t('exportSettings' /* i18n: 导出设置 */) })
    } finally {
      exporting.value = false
    }
  }

  function pickImport(): void {
    importInput.value?.click()
  }

  async function onImportFile(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement
    const file = input.files?.[0]
    input.value = ''
    if (!file) return
    importing.value = true
    try {
      const parsed = JSON.parse(await file.text()) as Record<string, unknown>
      const confirmed = await notify.confirm({
        title: t('importSettings' /* i18n: 导入设置 */),
        content: t(
          'importSettingsConfirm' /* i18n: 将用文件中的设置覆盖同名项；监视目录、代理与凭证会立即生效。 */,
        ),
        positiveText: t('importSettings' /* i18n: 导入设置 */),
      })
      if (!confirmed) return
      onImported(await uploadSettingsImport(parsed))
      notify.toast.success(t('settingsImported' /* i18n: 设置已导入 */))
    } catch (error) {
      notify.fromError(error, { context: t('importSettings' /* i18n: 导入设置 */) })
    } finally {
      importing.value = false
    }
  }

  return { exporting, importing, importInput, doExport, pickImport, onImportFile }
}
