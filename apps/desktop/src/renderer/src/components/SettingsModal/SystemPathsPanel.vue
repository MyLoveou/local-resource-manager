<template>
  <div class="sys-paths">
    <p class="set-modal__about">
      {{ t('db99fc17ded0fa5f') }} {{ view?.system.backendVersion ?? '—' }}
    </p>

    <AppRootPanel :data-root="dataRoot" :disabled="relocating" @update:root="appRoot = $event" />

    <div class="sys-paths__root">
      <div class="set-modal__path-head">
        <div class="set-modal__label">
          {{ t('79eda3c0c5a7c7a0') }}
        </div>
        <div class="set-modal__path-buttons">
          <n-button size="tiny" :disabled="!dataRoot || relocating" @click="openDir(dataRoot)">
            {{ t('fe5713fd68887100') }}
          </n-button>
          <n-button
            size="tiny"
            type="primary"
            :loading="relocating"
            :disabled="relocating || !!appRoot"
            :title="appRoot ? t('33d6da318af1a363') : undefined"
            @click="migrateDataDir"
          >
            {{ t('b9477eba7bd4e204') }}
          </n-button>
        </div>
      </div>
      <div class="set-modal__value">
        {{ dataRoot || '—' }}
      </div>
      <n-progress
        v-if="relocating"
        type="line"
        :percentage="relocatePercent"
        :height="6"
        :show-indicator="false"
      />
      <p v-if="relocating" class="set-modal__hint sys-paths__progress">
        {{ relocateDetail }}
      </p>
    </div>

    <div v-for="row in paths" :key="row.key" class="set-modal__path">
      <div class="set-modal__path-head">
        <div class="set-modal__label">
          {{ row.label }}
        </div>
        <div class="set-modal__path-buttons">
          <n-button size="tiny" :disabled="!row.path" @click="openDir(row.path)">
            {{ t('fe5713fd68887100') }}
          </n-button>
          <n-button
            size="tiny"
            type="primary"
            :disabled="row.key === 'dbPath'"
            :title="row.key === 'dbPath' ? t('80ad7a4ef2c243d9') : undefined"
            @click="changeSystemPath(row)"
          >
            {{ t('2fc45eabf7a1c77d') }}
          </n-button>
        </div>
      </div>
      <div class="set-modal__value">
        {{ row.path }}
      </div>
    </div>
    <p class="set-modal__hint">
      数据库随「数据目录」一起迁移；资源库路径仅在空库时允许单独修改。
      迁移完成需重启应用生效，旧数据会保留在原位置。
    </p>
    <div class="set-modal__backup-target">
      <span>{{ t('4b6d9e2592bacfbe') }}{{ view?.system.backupDir || '—' }}</span>
      <n-button
        size="tiny"
        @click="
          changeSystemPath({
            key: 'backupDir',
            label: t('13e78712dc924df1'),
            path: view?.system.backupDir ?? '',
          })
        "
      >
        {{ t('855b9bd7dd8306a3') }}
      </n-button>
    </div>
    <div class="set-modal__actions">
      <n-button
        size="small"
        type="primary"
        :loading="backing"
        :disabled="relocating"
        @click="doBackup"
      >
        {{ t('db9ddc85b4531fc8') }}
      </n-button>
      <n-button
        size="small"
        :loading="thumbRepairing"
        :disabled="relocating"
        @click="doRepairThumbnails"
      >
        {{ t('881e6c3ab0ed7ecf') }}
      </n-button>
      <n-button size="small" :loading="restoring" :disabled="relocating" @click="doRestore">
        {{ t('709e37654bcda33c') }}
      </n-button>
    </div>
    <p class="set-modal__hint">
      {{ t('20c1c1660452c239') }}
    </p>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, onBeforeUnmount, ref } from 'vue'
import { NButton, NProgress } from 'naive-ui'
import { notify } from '@/application/notify'
import AppRootPanel from './AppRootPanel.vue'
import {
  backupLibrary,
  getRelocateStatus,
  patchSystemSettings,
  prepareRestore,
  relocateData,
  type RelocateStatus,
  type SettingsView,
} from '@/infrastructure/http/settings'
import { backfillThumbnails } from '@/infrastructure/http/photos'
import { useLibraryStore } from '@/application/stores/library'
import { SYSTEM_SETTING_PATH_MAP } from '@/static'
const props = defineProps<{
  view: SettingsView | null
}>()
const emit = defineEmits<{
  'update:view': [SettingsView]
}>()
const library = useLibraryStore()
const backing = ref(false)
const thumbRepairing = ref(false)
const restoring = ref(false)
const relocating = ref(false)
const relocateStatus = ref<RelocateStatus | null>(null)
let pollTimer: number | null = null
const PHASE_LABEL: Record<string, string> = {
  idle: t('9faee2309856ce63'),
  preparing: t('e10b66a1ae9d03c4'),
  copying: t('8eecdfc209e2b27d'),
  rewriting: t('5f0d437bae117a6b'),
  done: t('cb8e5f254d1dac91'),
  error: t('d7aa3780c3580f58'),
}
const paths = computed(() => {
  const sys = props.view?.system
  if (!sys) return []
  return Object.entries(SYSTEM_SETTING_PATH_MAP).map(([key, label]) => ({
    key,
    label,
    path: sys[key as keyof SettingsView['system']],
  }))
})

/** 数据目录 = 数据库文件所在目录 */
const dataRoot = computed(() => parentDir(props.view?.system.dbPath ?? ''))
/** 统一根目录（由 AppRootPanel 汇报）；启用后不允许再单独迁移数据目录 */
const appRoot = ref<string | null>(null)
function parentDir(value: string): string {
  const trimmed = value.replace(/[\\/]+$/, '')
  const index = Math.max(trimmed.lastIndexOf('\\'), trimmed.lastIndexOf('/'))
  return index >= 2 ? trimmed.slice(0, index) : trimmed
}
const relocatePercent = computed(() => {
  const status = relocateStatus.value
  if (!status?.totalBytes) return 0
  return Math.min(100, Math.round((status.copiedBytes / status.totalBytes) * 100))
})
const relocateDetail = computed(() => {
  const status = relocateStatus.value
  if (!status) return t('2d2735a8b9e0d7c0')
  const parts = [PHASE_LABEL[status.phase] ?? status.phase]
  if (status.totalBytes) {
    parts.push(`${formatBytes(status.copiedBytes)} / ${formatBytes(status.totalBytes)}`)
  }
  const name = status.current?.split(/[\\/]/).pop()
  if (name) parts.push(name)
  return parts.join(' · ')
})
function formatBytes(value = 0): string {
  if (value <= 0) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  const index = Math.min(Math.floor(Math.log(value) / Math.log(1024)), units.length - 1)
  const size = value / 1024 ** index
  return `${size >= 100 || index === 0 ? size.toFixed(0) : size.toFixed(1)} ${units[index]}`
}
function stopPolling(timer: number | null): void {
  if (timer !== null) window.clearInterval(timer)
  if (pollTimer === timer) pollTimer = null
}
async function migrateDataDir(): Promise<void> {
  const api = window.electron
  if (!api?.selectDirectory) {
    notify.toast.error(t('1ae145b943e11eff'))
    return
  }
  if (appRoot.value) {
    notify.toast.info(t('3fa41df325e2b4ae'))
    return
  }
  const target = await api.selectDirectory()
  if (!target) return
  const confirmed = await notify.confirm({
    title: t('fe8827df637e4c1d'),
    content:
      t('30586f2d1467d122', {
        name1: target,
      }) +
      t('c239be909dc780f2') +
      t('0876e12570d7bc25'),
    positiveText: t('2e3ac2d453cc1ee1'),
  })
  if (!confirmed) return
  relocating.value = true
  relocateStatus.value = {
    phase: 'preparing',
    copiedBytes: 0,
    totalBytes: 0,
  }
  const timer = window.setInterval(() => {
    void getRelocateStatus()
      .then((status) => {
        relocateStatus.value = status
      })
      .catch(() => {
        /* 主请求会给出错误 */
      })
  }, 800)
  pollTimer = timer
  try {
    const result = await relocateData(target)
    stopPolling(timer)
    const saved = await api.setDataRoot?.(result.dataRoot)
    if (!saved || !saved.ok) {
      const reason = saved && !saved.ok ? saved.message : t('177329ec3ac36a23')
      notify.toast.warning(
        t('065aaa9c0c6769c5', {
          name1: result.dataRoot,
          name2: reason,
        }),
      )
      return
    }
    const restart = await notify.confirm({
      title: t('c985b3dd7a25992b'),
      content: t('2ccc70367660a574', {
        name1: result.dataRoot,
      }),
      positiveText: t('6f197c5ef045a6c7'),
      negativeText: t('80cd81b7951ddab2'),
    })
    if (restart) await api.relaunch()
    else notify.toast.warning(t('04bc70f18e11e65d'))
  } catch (error) {
    notify.fromError(error, {
      context: t('fe8827df637e4c1d'),
    })
  } finally {
    stopPolling(timer)
    relocating.value = false
  }
}
onBeforeUnmount(() => stopPolling(pollTimer))
async function changeSystemPath(item: { key: string; path: string; label: string }): Promise<void> {
  const api = window.electron
  if (!api?.selectDirectory) {
    notify.toast.error(t('1ae145b943e11eff'))
    return
  }
  const result = await api.selectDirectory()
  if (!result) return
  const current = props.view?.system
  if (!current) return
  // 只提交可写字段：backendVersion 等只读字段会被后端的严格校验拒绝
  const body = {
    dbPath: current.dbPath,
    libraryPath: current.libraryPath,
    logDir: current.logDir,
    downloadDir: current.downloadDir,
    backupDir: current.backupDir,
    [item.key]: result,
  }
  try {
    emit('update:view', await patchSystemSettings(body))
    notify.toast.success(t('ad7ec2fa3f986672'))
  } catch (error) {
    notify.fromError(error, {
      context: t('5f28daac5e5fabce'),
    })
  }
}
async function openDir(path: string): Promise<void> {
  const api = window.electron
  if (!api?.openAny) {
    notify.toast.error(t('ce68a7b25d8372fe'))
    return
  }
  const result = await api.openAny(path)
  if (!result.ok)
    notify.fromError(new Error(result.message), {
      context: t('3e6cb85939f4e272'),
    })
}
async function doBackup(): Promise<void> {
  backing.value = true
  try {
    const result = await backupLibrary()
    notify.toast.success(
      t('61bdd7671c316e0d', {
        name1: result.path,
      }),
    )
  } catch (error) {
    notify.fromError(error, {
      context: t('badab5a4600b1266'),
    })
  } finally {
    backing.value = false
  }
}
async function doRepairThumbnails(): Promise<void> {
  if (
    !(await notify.confirm({
      title: t('881e6c3ab0ed7ecf'),
      content: t('c3ea3b1374f020e1'),
    }))
  )
    return
  thumbRepairing.value = true
  try {
    const result = await backfillThumbnails(true)
    library.invalidate({
      resources: true,
      home: true,
      collections: true,
      savedViews: true,
      tags: true,
    })
    notify.toast.success(
      t('47d04557791cf466', {
        name1: result.repaired,
        name2: result.skipped,
        name3: result.failed,
      }),
    )
  } catch (error) {
    notify.fromError(error, {
      context: t('881e6c3ab0ed7ecf'),
    })
  } finally {
    thumbRepairing.value = false
  }
}
async function doRestore(): Promise<void> {
  const files = await window.electron?.selectFiles([
    {
      name: t('3ce2f0ac1963e4e4'),
      extensions: ['zip'],
    },
  ])
  const path = files?.[0]
  if (!path) return
  if (
    !(await notify.confirm({
      title: t('709e37654bcda33c'),
      content: t('251296bd79da40ed'),
    }))
  )
    return
  restoring.value = true
  try {
    await prepareRestore(path)
    notify.toast.success(t('f7979d17d07ce1a0'))
    if (window.electron?.relaunch) {
      await window.electron.relaunch()
    } else {
      notify.toast.warning(t('5698a0ad330a8e2b'))
    }
  } catch (error) {
    notify.fromError(error, {
      context: t('77fca21167fa4595'),
    })
  } finally {
    restoring.value = false
  }
}
</script>

<style scoped lang="less">
.set-modal__hint {
  font-size: 12px;
  color: var(--sm-color-text-muted);
  margin: 0 0 8px;
}

.set-modal__about {
  font-size: 13px;
  margin: 0 0 var(--sm-space-3);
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

.set-modal__path {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: var(--sm-space-3);
  padding-bottom: var(--sm-space-3);
  border-bottom: 1px solid var(--sm-color-border, rgba(0, 0, 0, 0.08));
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

.set-modal__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.set-modal__backup-target {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
  color: var(--sm-color-text-muted);
  font-size: 12px;
  word-break: break-all;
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
