<template>
  <div class="sys-paths">
    <p class="set-modal__about">
      后端 {{ view?.system.backendVersion ?? '—' }}
    </p>

    <AppRootPanel
      :data-root="dataRoot"
      :disabled="relocating"
      @update:root="appRoot = $event"
    />

    <div class="sys-paths__root">
      <div class="set-modal__path-head">
        <div class="set-modal__label">
          数据目录（数据库 / 资源库 / 备份 / 模型）
        </div>
        <div class="set-modal__path-buttons">
          <n-button
            size="tiny"
            :disabled="!dataRoot || relocating"
            @click="openDir(dataRoot)"
          >
            打开
          </n-button>
          <n-button
            size="tiny"
            type="primary"
            :loading="relocating"
            :disabled="relocating || !!appRoot"
            :title="appRoot ? '统一根目录下不支持迁移；先关闭统一根目录' : undefined"
            @click="migrateDataDir"
          >
            迁移…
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
      <p
        v-if="relocating"
        class="set-modal__hint sys-paths__progress"
      >
        {{ relocateDetail }}
      </p>
    </div>

    <div
      v-for="row in paths"
      :key="row.key"
      class="set-modal__path"
    >
      <div class="set-modal__path-head">
        <div class="set-modal__label">
          {{ row.label }}
        </div>
        <div class="set-modal__path-buttons">
          <n-button
            size="tiny"
            :disabled="!row.path"
            @click="openDir(row.path)"
          >
            打开
          </n-button>
          <n-button
            size="tiny"
            type="primary"
            :disabled="row.key === 'dbPath'"
            :title="row.key === 'dbPath' ? '数据库随数据目录迁移' : undefined"
            @click="changeSystemPath(row)"
          >
            修改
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
      <span>备份位置：{{ view?.system.backupDir || '—' }}</span>
      <n-button
        size="tiny"
        @click="changeSystemPath({ key: 'backupDir', label: '备份', path: view?.system.backupDir ?? '' })"
      >
        更改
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
        备份库和图片
      </n-button>
      <n-button
        size="small"
        :loading="thumbRepairing"
        :disabled="relocating"
        @click="doRepairThumbnails"
      >
        重建缩略图
      </n-button>
      <n-button
        size="small"
        :loading="restoring"
        :disabled="relocating"
        @click="doRestore"
      >
        恢复备份
      </n-button>
    </div>
    <p class="set-modal__hint">
      恢复会先校验备份，然后重启应用替换当前数据库和图片。
    </p>
  </div>
</template>

<script setup lang="ts">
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

const props = defineProps<{ view: SettingsView | null }>()
const emit = defineEmits<{ 'update:view': [SettingsView] }>()

const library = useLibraryStore()
const backing = ref(false)
const thumbRepairing = ref(false)
const restoring = ref(false)
const relocating = ref(false)
const relocateStatus = ref<RelocateStatus | null>(null)
let pollTimer: number | null = null

const PHASE_LABEL: Record<string, string> = {
  idle: '空闲',
  preparing: '准备中',
  copying: '复制中',
  rewriting: '改写路径',
  done: '完成',
  error: '失败',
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
  if (!status) return '准备中…'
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
    notify.toast.error('当前环境不能选择文件夹')
    return
  }
  if (appRoot.value) {
    notify.toast.info('统一根目录下不支持迁移；请先关闭统一根目录')
    return
  }
  const target = await api.selectDirectory()
  if (!target) return
  const confirmed = await notify.confirm({
    title: '迁移数据目录',
    content:
      `将把数据库、资源库、备份与模型复制到 ${target}。` +
      '目标文件夹必须为空；过程中请勿导入或关闭应用。' +
      '完成后需要重启，旧数据会保留在原位置。',
    positiveText: '开始迁移',
  })
  if (!confirmed) return

  relocating.value = true
  relocateStatus.value = { phase: 'preparing', copiedBytes: 0, totalBytes: 0 }
  const timer = window.setInterval(() => {
    void getRelocateStatus()
      .then((status) => { relocateStatus.value = status })
      .catch(() => { /* 主请求会给出错误 */ })
  }, 800)
  pollTimer = timer
  try {
    const result = await relocateData(target)
    stopPolling(timer)
    const saved = await api.setDataRoot?.(result.dataRoot)
    if (!saved || !saved.ok) {
      const reason = saved && !saved.ok ? saved.message : '当前版本不支持写入数据目录配置'
      notify.toast.warning(
        `数据已复制到 ${result.dataRoot}，但记录新位置失败：${reason}。请查看日志后手动处理。`,
      )
      return
    }
    const restart = await notify.confirm({
      title: '迁移完成',
      content: `数据已复制到 ${result.dataRoot}，重启应用后生效。现在重启？`,
      positiveText: '立即重启',
      negativeText: '稍后',
    })
    if (restart) await api.relaunch()
    else notify.toast.warning('迁移完成，请尽快重启：重启前的修改只会写入旧库')
  } catch (error) {
    notify.fromError(error, { context: '迁移数据目录' })
  } finally {
    stopPolling(timer)
    relocating.value = false
  }
}

onBeforeUnmount(() => stopPolling(pollTimer))

async function changeSystemPath(item: { key: string; path: string; label: string }): Promise<void> {
  const api = window.electron
  if (!api?.selectDirectory) {
    notify.toast.error('当前环境不能选择文件夹')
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
    notify.toast.success('已保存')
  } catch (error) {
    notify.fromError(error, { context: '保存系统路径' })
  }
}

async function openDir(path: string): Promise<void> {
  const api = window.electron
  if (!api?.openAny) {
    notify.toast.error('当前环境不能打开文件夹')
    return
  }
  const result = await api.openAny(path)
  if (!result.ok) notify.fromError(new Error(result.message), { context: '打开文件夹' })
}

async function doBackup(): Promise<void> {
  backing.value = true
  try {
    const result = await backupLibrary()
    notify.toast.success(`已备份到 ${result.path}`)
  } catch (error) {
    notify.fromError(error, { context: '备份资源库' })
  } finally {
    backing.value = false
  }
}

async function doRepairThumbnails(): Promise<void> {
  if (
    !(await notify.confirm({
      title: '重建缩略图',
      content: '将重建图片缩略图，照片较多时可能需要几分钟。继续？',
    }))
  ) return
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
      `缩略图完成：修复 ${result.repaired}，跳过 ${result.skipped}，失败 ${result.failed}`,
    )
  } catch (error) {
    notify.fromError(error, { context: '重建缩略图' })
  } finally {
    thumbRepairing.value = false
  }
}

async function doRestore(): Promise<void> {
  const files = await window.electron?.selectFiles([
    { name: '资源管理器备份', extensions: ['zip'] },
  ])
  const path = files?.[0]
  if (!path) return
  if (
    !(await notify.confirm({
      title: '恢复备份',
      content: '恢复会替换当前数据库和图片，并在完成后重启应用。继续？',
    }))
  ) return
  restoring.value = true
  try {
    await prepareRestore(path)
    notify.toast.success('备份已校验，应用即将重启并恢复')
    if (window.electron?.relaunch) {
      await window.electron.relaunch()
    } else {
      notify.toast.warning('请手动重启应用以完成恢复')
    }
  } catch (error) {
    notify.fromError(error, { context: '准备恢复备份' })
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
