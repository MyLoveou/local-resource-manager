<template>
  <div class="path-picker">
    <NInput
      :value="modelValue"
      :placeholder="placeholder"
      :disabled="disabled"
      @update:value="onInput"
    />
    <div class="path-picker__actions">
      <NButton
        size="tiny"
        :loading="picking"
        :disabled="disabled || !pickerAvailable"
        :title="
          pickerAvailable
            ? undefined
            : t('gamePathPickerUnavailable' /* i18n: 仅在桌面应用中可用 */)
        "
        @click="pick"
      >
        {{
          mode === 'directory'
            ? t('chooseDirectory' /* i18n: 选择目录… */)
            : t('gameChooseFile' /* i18n: 选择文件… */)
        }}
      </NButton>
      <NButton
        v-if="clearable"
        size="tiny"
        quaternary
        :disabled="disabled || !modelValue"
        @click="emit('update:modelValue', '')"
      >
        {{ t('clear' /* i18n: 清空 */) }}
      </NButton>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 路径字段：可编辑输入 + 系统目录/文件选择器。
 * 只负责取值与回填；不含保存等业务流程。取消/空结果 no-op，选择器异常走既有 notify。
 */
import { NButton, NInput } from 'naive-ui'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { notify } from '@/application/notify'

type PathPickerFilter = { name: string; extensions: string[] }

const props = withDefaults(
  defineProps<{
    modelValue: string
    mode: 'directory' | 'file'
    filters?: PathPickerFilter[]
    placeholder?: string
    clearable?: boolean
    disabled?: boolean
  }>(),
  { filters: () => [], placeholder: '', clearable: false, disabled: false },
)
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
const { t } = useI18n()
const picking = ref(false)

const pickerAvailable = computed(() => {
  const api = window.electron
  return props.mode === 'directory'
    ? typeof api?.selectDirectory === 'function'
    : typeof api?.selectFiles === 'function'
})

function onInput(value: string): void {
  emit('update:modelValue', value)
}

async function pick(): Promise<void> {
  const api = window.electron
  if (!api || props.disabled || picking.value || !pickerAvailable.value) return
  picking.value = true
  try {
    if (props.mode === 'directory') {
      const selected = await api.selectDirectory()
      if (selected) emit('update:modelValue', selected)
      return
    }
    const selected = await api.selectFiles(
      props.filters.map((item) => ({ ...item, extensions: [...item.extensions] })),
    )
    const first = selected[0]
    if (first) emit('update:modelValue', first)
  } catch (caught) {
    notify.fromError(caught, {
      context:
        props.mode === 'directory'
          ? t('chooseDirectory' /* i18n: 选择目录… */)
          : t('gameChooseFile' /* i18n: 选择文件… */),
    })
  } finally {
    picking.value = false
  }
}
</script>

<style scoped>
.path-picker {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
  min-width: 0;
}

.path-picker :deep(.n-input) {
  width: 100%;
  min-width: 0;
}

.path-picker__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sm-space-1);
}
</style>
