<template>
  <div class="sys-paths__root">
    <div class="set-modal__path-head">
      <div class="set-modal__label">
        {{ t('66d2b953106c2b1b') }}
      </div>
      <div class="set-modal__path-buttons">
        <n-button v-if="root" size="tiny" :disabled="disabled || busy" @click="openDir(root)">
          {{ t('fe5713fd68887100') }}
        </n-button>
        <n-button v-if="root" size="tiny" :loading="busy" :disabled="disabled" @click="disable">
          {{ t('40ca42b5d43c9ba4') }}
        </n-button>
        <n-button
          v-else
          size="tiny"
          type="primary"
          :loading="busy"
          :disabled="disabled || !dataRoot"
          @click="enable"
        >
          {{ t('4b0d552b490f97b8') }}
        </n-button>
      </div>
    </div>
    <div class="set-modal__value">
      {{ root || t('0f1fd501641cbdee') }}
    </div>
    <p v-if="root" class="set-modal__hint sys-paths__progress">
      {{ t('81a7512412950d7c') }} {{ root }}\logs · 缓存 {{ root }}\cache（重启后生效）
    </p>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { onMounted, ref } from 'vue'
import { NButton } from 'naive-ui'
import { notify } from '@/application/notify'
const props = defineProps<{
  dataRoot: string
  disabled?: boolean
}>()
const emit = defineEmits<{
  'update:root': [string | null]
}>()
const root = ref<string | null>(null)
const busy = ref(false)
async function loadState(): Promise<void> {
  const api = window.electron
  if (!api?.getAppRoot) {
    emit('update:root', null)
    return
  }
  try {
    const state = await api.getAppRoot()
    root.value = state.root
  } catch {
    root.value = null
  }
  emit('update:root', root.value)
}
onMounted(() => {
  void loadState()
})
async function enable(): Promise<void> {
  const api = window.electron
  if (!api?.enableAppRoot || !props.dataRoot) {
    notify.toast.error(t('b74ac947ec6a063a'))
    return
  }
  const confirmed = await notify.confirm({
    title: t('9d7673aabc1afb0d'),
    content:
      t('574c8a2bb8770ef7', {
        name1: props.dataRoot,
      }) + t('585b9ea95454106c'),
    positiveText: t('4b0d552b490f97b8'),
  })
  if (!confirmed) return
  busy.value = true
  try {
    const result = await api.enableAppRoot(props.dataRoot)
    if (!result.ok) {
      notify.toast.error(result.message)
      return
    }
    await loadState()
    const restart = await notify.confirm({
      title: t('df1868b13497fc2f'),
      content: t('2adffeb07b36ef32'),
      positiveText: t('6f197c5ef045a6c7'),
      negativeText: t('80cd81b7951ddab2'),
    })
    if (restart) await api.relaunch()
    else notify.toast.warning(t('8b4c0879ee1b34bc'))
  } finally {
    busy.value = false
  }
}
async function disable(): Promise<void> {
  const api = window.electron
  if (!api?.disableAppRoot) return
  const confirmed = await notify.confirm({
    title: t('b555c2347e3685c0'),
    content: t('f741bc26b10e8087', {
      name1: props.dataRoot,
    }),
    positiveText: t('40ca42b5d43c9ba4'),
  })
  if (!confirmed) return
  busy.value = true
  try {
    const result = await api.disableAppRoot()
    if (!result.ok) {
      notify.toast.error(result.message)
      return
    }
    await loadState()
    const restart = await notify.confirm({
      title: t('8fab5aa5a1717f33'),
      content: t('a492c580eb98886a'),
      positiveText: t('6f197c5ef045a6c7'),
      negativeText: t('80cd81b7951ddab2'),
    })
    if (restart) await api.relaunch()
  } finally {
    busy.value = false
  }
}
async function openDir(path: string): Promise<void> {
  const api = window.electron
  if (!api?.openAny) return
  const result = await api.openAny(path)
  if (!result.ok)
    notify.fromError(new Error(result.message), {
      context: t('3e6cb85939f4e272'),
    })
}
</script>

<style scoped lang="less">
.set-modal__hint {
  font-size: 12px;
  color: var(--sm-color-text-muted);
  margin: 0 0 8px;
}

.sys-paths__root {
  margin-bottom: var(--sm-space-3);
  padding-bottom: var(--sm-space-3);
  border-bottom: 1px solid var(--sm-color-border, rgba(0, 0, 0, 0.08));
}

.sys-paths__progress {
  margin-top: 6px;
  margin-bottom: 0;
  word-break: break-all;
}

.set-modal__path-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.set-modal__path-buttons {
  display: flex;
  flex-shrink: 0;
  gap: 6px;
}

.set-modal__label {
  font-size: 12px;
  color: var(--sm-color-text-muted);
}

.set-modal__value {
  font-size: 12px;
  line-height: 1.45;
  word-break: break-all;
}
</style>
