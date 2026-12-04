<template>
  <div class="sys-paths__root">
    <div class="set-modal__path-head">
      <div class="set-modal__label">
        {{ t('unifiedRootDirectoryDataLogsCache' /* i18n: 统一根目录（数据 / 日志 / 缓存） */) }}
      </div>
      <div class="set-modal__path-buttons">
        <n-button v-if="root" size="tiny" :disabled="disabled || busy" @click="openDir(root)">
          {{ t('open' /* i18n: 打开 */) }}
        </n-button>
        <n-button v-if="root" size="tiny" :loading="busy" :disabled="disabled" @click="disable">
          {{ t('close' /* i18n: 关闭 */) }}
        </n-button>
        <n-button
          v-else
          size="tiny"
          type="primary"
          :loading="busy"
          :disabled="disabled || !dataRoot"
          @click="enable"
        >
          {{ t('enable' /* i18n: 启用 */) }}
        </n-button>
      </div>
    </div>
    <div class="set-modal__value">
      {{ root || t('disabledLogsAndCacheAreIn' /* i18n: 未启用：日志与缓存在系统目录 */) }}
    </div>
    <p v-if="root" class="set-modal__hint sys-paths__progress">
      {{
        t(
          'hardcodedCLogsAndCachePaths' /* i18n: 日志 {root}\logs · 缓存 {root}\cache（重启后生效） */,
          { root },
        )
      }}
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
    notify.toast.error(
      t('unifiedRootDirectoryIsNotSupported' /* i18n: 当前环境不支持启用统一根目录 */),
    )
    return
  }
  const confirmed = await notify.confirm({
    title: t('enableUnifiedRootDirectory' /* i18n: 启用统一根目录 */),
    content:
      t(
        'logsAndCacheWillBeCollected' /* i18n: 将把日志与缓存收进 {name1}，并尽量复制当前界面偏好（主题、最近搜索）。 */,
        {
          name1: props.dataRoot,
        },
      ) + t('takesEffectAfterARestartData' /* i18n: 需要重启生效；数据不会移动。 */),
    positiveText: t('enable' /* i18n: 启用 */),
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
      title: t('unifiedRootDirectoryEnabled' /* i18n: 已启用统一根目录 */),
      content: t(
        'afterARestartLogsAndCache' /* i18n: 重启后日志与缓存都会写入该目录。现在重启？ */,
      ),
      positiveText: t('restartNow' /* i18n: 立即重启 */),
      negativeText: t('later' /* i18n: 稍后 */),
    })
    if (restart) await api.relaunch()
    else
      notify.toast.warning(
        t('enabledRestartSoonSoLogsAnd' /* i18n: 已启用，请尽快重启使日志与缓存切换过去 */),
      )
  } finally {
    busy.value = false
  }
}
async function disable(): Promise<void> {
  const api = window.electron
  if (!api?.disableAppRoot) return
  const confirmed = await notify.confirm({
    title: t('disableUnifiedRootDirectory' /* i18n: 关闭统一根目录 */),
    content: t(
      'logsAndCacheWillReturnTo' /* i18n: 日志与缓存将回到系统目录；数据仍在 {name1}，不会移动。需要重启生效。 */,
      {
        name1: props.dataRoot,
      },
    ),
    positiveText: t('close' /* i18n: 关闭 */),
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
      title: t('unifiedRootDirectoryDisabled' /* i18n: 已关闭统一根目录 */),
      content: t('afterARestartLogsAndCache2' /* i18n: 重启后日志与缓存回到系统目录。现在重启？ */),
      positiveText: t('restartNow' /* i18n: 立即重启 */),
      negativeText: t('later' /* i18n: 稍后 */),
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
      context: t('openFolder' /* i18n: 打开文件夹 */),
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
