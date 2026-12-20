<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NModal } from 'naive-ui'
import { useSettingsTransfer, type SettingsView } from '@/hooks/useSettingsTransfer'

defineProps<{ disabled?: boolean }>()
const emit = defineEmits<{ imported: [view: SettingsView] }>()
const { t } = useI18n()
const {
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
} = useSettingsTransfer((view) => emit('imported', view))

function onSecretShow(value: boolean): void {
  if (!value) closeSecretDialog()
}
</script>

<template>
  <div class="settings-transfer">
    <n-button size="small" :loading="exporting" :disabled="disabled" @click="doExport">
      {{ t('exportSettings' /* i18n: 导出设置 */) }}
    </n-button>
    <n-button size="small" :disabled="disabled" @click="openExportSecrets">
      {{ t('exportSettingsWithCredentials' /* i18n: 导出凭证（加密） */) }}
    </n-button>
    <n-button size="small" :loading="importing" :disabled="disabled" @click="pickImport">
      {{ t('importSettings' /* i18n: 导入设置 */) }}
    </n-button>
    <input
      ref="importInput"
      class="settings-transfer__file"
      type="file"
      accept="application/json,.json"
      @change="onImportFile"
    />
  </div>
  <p class="set-modal__hint">
    {{
      t(
        'settingsExportHint' /* i18n: 导出为 JSON（不含凭证，可安全分享）。如需迁移凭证，请使用「导出凭证（加密）」并设置口令；导入会合并覆盖同名设置，不会删除未包含的项。 */,
      )
    }}
  </p>

  <n-modal
    :show="secretDialog !== null"
    preset="card"
    :title="
      secretDialog === 'import'
        ? t('importSettingsPassphraseTitle' /* i18n: 导入加密凭证 */)
        : t('exportSettingsWithCredentials' /* i18n: 导出凭证（加密） */)
    "
    class="sm-dialog--sm"
    :mask-closable="!secretBusy"
    :closable="!secretBusy"
    @update:show="onSecretShow"
  >
    <p class="settings-transfer__secret-hint">
      {{
        secretDialog === 'import'
          ? t(
              'settingsImportPassphraseHint' /* i18n: 此文件包含加密凭证，请输入导出时设置的口令。 */,
            )
          : t(
              'settingsPassphraseHint' /* i18n: 口令至少 8 位；凭证用该口令加密，忘记口令将无法恢复。 */,
            )
      }}
    </p>
    <n-input
      v-model:value="passphrase"
      type="password"
      show-password-on="click"
      :disabled="secretBusy"
      :placeholder="t('settingsPassphrase' /* i18n: 口令 */)"
    />
    <n-input
      v-if="secretDialog === 'export'"
      v-model:value="passphraseAgain"
      class="settings-transfer__secret-again"
      type="password"
      show-password-on="click"
      :disabled="secretBusy"
      :placeholder="t('settingsPassphraseAgain' /* i18n: 再次输入口令 */)"
    />
    <p v-if="secretError" class="settings-transfer__secret-error">{{ secretError }}</p>
    <template #footer>
      <div class="settings-transfer__secret-actions">
        <n-button size="small" :disabled="secretBusy" @click="closeSecretDialog">
          {{ t('cancel' /* i18n: 取消 */) }}
        </n-button>
        <n-button size="small" type="primary" :loading="secretBusy" @click="submitSecretDialog">
          {{ t('ok' /* i18n: 确定 */) }}
        </n-button>
      </div>
    </template>
  </n-modal>
</template>

<style scoped>
.settings-transfer {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sm-space-2);
}
.settings-transfer__file {
  display: none;
}
.settings-transfer__secret-hint {
  margin: 0 0 var(--sm-space-2);
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}
.settings-transfer__secret-again {
  margin-top: var(--sm-space-2);
}
.settings-transfer__secret-error {
  margin: var(--sm-space-2) 0 0;
  font-size: var(--sm-font-xs);
  color: var(--sm-color-danger);
}
.settings-transfer__secret-actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--sm-space-2);
}
</style>
