import { computed, ref } from 'vue'
import { t } from '@/i18n'
import { notify } from '@/application/notify'
import { patchSystemSettings, type SettingsView } from '@/infrastructure/http/settings'
export type { SettingsView } from '@/infrastructure/http/settings'

export type ImportStorageMode = 'auto' | 'hardlink' | 'copy'

export function useImportStorageMode(getView: () => SettingsView | null) {
  const saving = ref(false)
  const mode = computed<ImportStorageMode>(() => getView()?.system.importStorageMode ?? 'auto')
  const options = computed(() => [
    { label: t('importStorageModeAuto' /* i18n: 自动（硬链接优先） */), value: 'auto' },
    { label: t('importStorageModeHardlink' /* i18n: 硬链接（失败回退复制） */), value: 'hardlink' },
    { label: t('importStorageModeCopy' /* i18n: 复制进库 */), value: 'copy' },
  ])

  async function save(value: ImportStorageMode): Promise<SettingsView | null> {
    const current = getView()?.system
    if (!current || value === mode.value) return null
    saving.value = true
    try {
      const view = await patchSystemSettings({
        dbPath: current.dbPath,
        libraryPath: current.libraryPath,
        logDir: current.logDir,
        downloadDir: current.downloadDir,
        backupDir: current.backupDir,
        importStorageMode: value,
      })
      notify.toast.success(t('saved' /* i18n: 已保存 */))
      return view
    } catch (error) {
      notify.fromError(error)
      return null
    } finally {
      saving.value = false
    }
  }
  return { mode, options, saving, save }
}
