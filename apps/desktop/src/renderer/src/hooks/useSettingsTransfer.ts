/** 设置导入导出：文件选择、下载与错误提示。 */
import { ref, type Ref } from 'vue'
import { notify } from '@/application/notify'
import { t } from '@/i18n'
import type { SettingsImportBody, SettingsView } from '@/infrastructure/http/settings'
import {
  downloadSettingsExport,
  downloadSettingsExportWithSecrets,
  uploadSettingsImport,
} from './useSettingsSave'

export type { SettingsView }

export type SecretDialogMode = 'export' | 'import'

export function useSettingsTransfer(onImported: (view: SettingsView) => void): {
  exporting: Ref<boolean>
  importing: Ref<boolean>
  importInput: Ref<HTMLInputElement | null>
  doExport: () => Promise<void>
  pickImport: () => void
  onImportFile: (event: Event) => Promise<void>
  secretDialog: Ref<SecretDialogMode | null>
  secretBusy: Ref<boolean>
  secretError: Ref<string>
  passphrase: Ref<string>
  passphraseAgain: Ref<string>
  openExportSecrets: () => void
  closeSecretDialog: () => void
  submitSecretDialog: () => Promise<void>
} {
  const exporting = ref(false)
  const importing = ref(false)
  const importInput = ref<HTMLInputElement | null>(null)

  const secretDialog = ref<SecretDialogMode | null>(null)
  const secretBusy = ref(false)
  const secretError = ref('')
  const passphrase = ref('')
  const passphraseAgain = ref('')
  let pendingImport: Record<string, unknown> | null = null

  function saveJsonFile(data: unknown, prefix: string): void {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    const stamp = new Date().toISOString().slice(0, 10)
    link.href = url
    link.download = `${prefix}-${stamp}.json`
    link.click()
    URL.revokeObjectURL(url)
  }

  function resetSecretFields(): void {
    passphrase.value = ''
    passphraseAgain.value = ''
    secretError.value = ''
  }

  async function doExport(): Promise<void> {
    exporting.value = true
    try {
      // 默认导出不含凭证，可安全分享/云同步
      const data = await downloadSettingsExport()
      saveJsonFile(data, 'settings')
      notify.toast.success(t('settingsExported' /* i18n: 设置已导出 */))
    } catch (error) {
      notify.fromError(error, { context: t('exportSettings' /* i18n: 导出设置 */) })
    } finally {
      exporting.value = false
    }
  }

  function openExportSecrets(): void {
    pendingImport = null
    resetSecretFields()
    secretDialog.value = 'export'
  }

  function closeSecretDialog(): void {
    if (secretBusy.value) return
    secretDialog.value = null
    pendingImport = null
    resetSecretFields()
  }

  async function submitSecretDialog(): Promise<void> {
    const mode = secretDialog.value
    if (!mode || secretBusy.value) return
    const secret = passphrase.value
    if (mode === 'export') {
      if (secret.trim().length < 8) {
        secretError.value = t('settingsPassphraseTooShort' /* i18n: 口令至少需要 8 位 */)
        return
      }
      if (secret !== passphraseAgain.value) {
        secretError.value = t('settingsPassphraseMismatch' /* i18n: 两次输入的口令不一致 */)
        return
      }
      secretError.value = ''
      secretBusy.value = true
      try {
        const data = await downloadSettingsExportWithSecrets(secret)
        saveJsonFile(data, 'settings-with-credentials')
        notify.toast.success(
          t('settingsExportedWithCredentials' /* i18n: 已导出加密凭证，请记住口令 */),
        )
        secretDialog.value = null
        resetSecretFields()
      } catch (error) {
        notify.fromError(error, {
          context: t('exportSettingsWithCredentials' /* i18n: 导出凭证（加密） */),
        })
      } finally {
        secretBusy.value = false
      }
      return
    }

    if (!secret) {
      secretError.value = t('settingsPassphraseRequired' /* i18n: 请输入口令 */)
      return
    }
    const file = pendingImport
    if (!file) {
      secretDialog.value = null
      return
    }
    secretError.value = ''
    secretBusy.value = true
    try {
      onImported(await uploadSettingsImport({ ...file, passphrase: secret }))
      notify.toast.success(t('settingsImported' /* i18n: 设置已导入 */))
      secretDialog.value = null
      pendingImport = null
      resetSecretFields()
    } catch (error) {
      notify.fromError(error, { context: t('importSettings' /* i18n: 导入设置 */) })
    } finally {
      secretBusy.value = false
    }
  }

  function pickImport(): void {
    importInput.value?.click()
  }

  function hasPlaintextSecrets(parsed: Record<string, unknown>): boolean {
    const value = parsed.secrets
    if (!value || typeof value !== 'object' || Array.isArray(value)) return false
    return Object.keys(value).length > 0
  }

  async function onImportFile(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement
    const file = input.files?.[0]
    input.value = ''
    if (!file) return
    importing.value = true
    try {
      const parsed = JSON.parse(await file.text()) as SettingsImportBody & Record<string, unknown>
      if (parsed.secretsEncrypted && typeof parsed.secretsEncrypted === 'object') {
        // 凭证已加密：先收集口令，不在这里直接导入
        pendingImport = parsed
        resetSecretFields()
        secretDialog.value = 'import'
        return
      }
      const legacyPlaintext = hasPlaintextSecrets(parsed)
      const confirmed = await notify.confirm({
        title: t('importSettings' /* i18n: 导入设置 */),
        content: legacyPlaintext
          ? t(
              'importLegacySecretsConfirm' /* i18n: 此文件包含明文凭证，导入后会写入本机并立即生效。确认导入？ */,
            )
          : t(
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

  return {
    exporting,
    importing,
    importInput,
    doExport,
    pickImport,
    onImportFile,
    secretDialog,
    secretBusy,
    secretError,
    passphrase,
    passphraseAgain,
    openExportSecrets,
    closeSecretDialog,
    submitSecretDialog,
  }
}
