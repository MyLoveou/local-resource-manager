<template>
  <div class="import-storage-mode">
    <div class="set-modal__path-head">
      <div class="set-modal__label">{{ t('importStorageMode' /* i18n: 导入存储方式 */) }}</div>
      <n-select
        size="small"
        class="import-storage-mode__select"
        :value="mode"
        :options="options"
        :loading="saving"
        :disabled="disabled || saving"
        @update:value="onSelect"
      />
    </div>
    <p class="set-modal__hint">
      {{
        t(
          'importStorageModeHint' /* i18n: 自动：同盘优先硬链接（不占额外空间，需 NTFS），失败或跨盘回退为复制。硬链接会共享源文件，修改或删除源会影响库内副本。 */,
        )
      }}
    </p>
    <p
      v-if="view?.system.libraryAvailable === false"
      class="set-modal__hint import-storage-mode__error"
    >
      {{ t('libraryUnavailable' /* i18n: 资源库目录当前不可用，请到「数据目录」重新定位。 */) }}
    </p>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { NSelect } from 'naive-ui'
import {
  useImportStorageMode,
  type ImportStorageMode,
  type SettingsView,
} from '@/hooks/useImportStorageMode'

const props = defineProps<{ view: SettingsView | null; disabled?: boolean }>()
const emit = defineEmits<{ 'update:view': [SettingsView] }>()
const { t } = useI18n()
const { mode, options, saving, save } = useImportStorageMode(() => props.view)

async function onSelect(value: ImportStorageMode): Promise<void> {
  const view = await save(value)
  if (view) emit('update:view', view)
}
</script>

<style scoped lang="less">
.import-storage-mode__select {
  width: 210px;
}
.import-storage-mode__error {
  color: var(--sm-color-danger);
}
</style>
