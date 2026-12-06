<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { NButton } from 'naive-ui'
import { useSettingsTransfer, type SettingsView } from '@/hooks/useSettingsTransfer'

defineProps<{ disabled?: boolean }>()
const emit = defineEmits<{ imported: [view: SettingsView] }>()
const { t } = useI18n()
const { exporting, importing, importInput, doExport, pickImport, onImportFile } =
  useSettingsTransfer((view) => emit('imported', view))
</script>

<template>
  <div class="settings-transfer">
    <n-button size="small" :loading="exporting" :disabled="disabled" @click="doExport">
      {{ t('exportSettings' /* i18n: 导出设置 */) }}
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
        'settingsExportHint' /* i18n: 导出为 JSON（含凭证，请妥善保管）；导入会合并覆盖同名设置，不会删除未包含的项。 */,
      )
    }}
  </p>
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
</style>
