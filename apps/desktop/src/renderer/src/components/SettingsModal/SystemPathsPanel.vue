<template>
  <div class="sys-paths">
    <p class="set-modal__about">
      {{ t('backend' /* i18n: 后端 */) }} {{ view?.system.backendVersion ?? '—' }}
    </p>

    <DesktopSettings />
    <AppRootPanel :data-root="dataRoot" :disabled="relocating" @update:root="appRoot = $event" />

    <div class="sys-paths__root">
      <div class="set-modal__path-head">
        <div class="set-modal__label">
          {{
            t(
              'dataDirectoryDatabaseLibraryBackupsModels' /* i18n: 数据目录（数据库 / 资源库 / 备份 / 模型） */,
            )
          }}
        </div>
        <div class="set-modal__path-buttons">
          <n-button size="tiny" :disabled="!dataRoot || relocating" @click="openDir(dataRoot)">
            {{ t('open' /* i18n: 打开 */) }}
          </n-button>
          <n-button
            size="tiny"
            type="primary"
            :loading="relocating"
            :disabled="relocating || !!appRoot"
            :title="
              appRoot
                ? t(
                    'migrationIsNotSupportedUnderA' /* i18n: 统一根目录下不支持迁移；先关闭统一根目录 */,
                  )
                : undefined
            "
            @click="migrateDataDir"
          >
            {{ t('migrate' /* i18n: 迁移数据目录 */) }}
          </n-button>
        </div>
      </div>
      <div class="set-modal__value">
        {{ dataRoot || '—' }}
      </div>
      <TaskProgress
        v-if="relocating"
        type="line"
        :percentage="relocatePercent"
        processing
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
            {{ t('open' /* i18n: 打开 */) }}
          </n-button>
          <n-button
            size="tiny"
            type="primary"
            :disabled="row.key === 'dbPath'"
            :title="
              row.key === 'dbPath'
                ? t('databaseMovesWithTheDataDirectory' /* i18n: 数据库随数据目录迁移 */)
                : undefined
            "
            @click="changeSystemPath(row)"
          >
            {{ t('change' /* i18n: 修改 */) }}
          </n-button>
        </div>
      </div>
      <div class="set-modal__value">
        {{ row.path }}
      </div>
    </div>
    <ImportStorageModeSetting
      :view="view"
      :disabled="relocating"
      @update:view="emit('update:view', $event)"
    />
    <p class="set-modal__hint">
      {{
        t(
          'hardcodedADataDirMigrationHint' /* i18n: 数据库随「数据目录」一起迁移；资源库路径仅在空库时允许单独修改。迁移完成需重启应用生效，旧数据会保留在原位置。 */,
        )
      }}
    </p>
    <div class="set-modal__backup-target">
      <span
        >{{ t('backupLocation' /* i18n: 备份位置： */) }}{{ view?.system.backupDir || '—' }}</span
      >
      <n-button
        size="tiny"
        @click="
          changeSystemPath({
            key: 'backupDir',
            label: t('backup' /* i18n: 备份 */),
            path: view?.system.backupDir ?? '',
          })
        "
      >
        {{ t('change2' /* i18n: 更改 */) }}
      </n-button>
    </div>
    <GameBackupSettings :view="view" @update:view="emit('update:view', $event)" />
    <div class="set-modal__actions">
      <n-button
        size="small"
        type="primary"
        :loading="backing"
        :disabled="relocating"
        @click="doBackup"
      >
        {{ t('backUpLibraryAndImages' /* i18n: 备份库和图片 */) }}
      </n-button>
      <n-button
        size="small"
        :loading="thumbRepairing"
        :disabled="relocating"
        @click="doRepairThumbnails"
      >
        {{ t('rebuildThumbnails' /* i18n: 重建缩略图 */) }}
      </n-button>
      <n-button size="small" :loading="restoring" :disabled="relocating" @click="doRestore">
        {{ t('restoreBackup' /* i18n: 恢复备份 */) }}
      </n-button>
      <SettingsTransferPanel :disabled="relocating" @imported="emit('update:view', $event)" />
    </div>
    <p class="set-modal__hint">
      {{
        t(
          'restoringValidatesTheBackupFirstThen' /* i18n: 恢复会先校验备份，然后重启应用替换当前数据库和图片。 */,
        )
      }}
    </p>
  </div>
</template>

<script setup lang="ts">
import TaskProgress from '@/components/TaskProgress.vue'
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, onBeforeUnmount, ref } from 'vue'
import { NButton } from 'naive-ui'
import { notify } from '@/application/notify'
import AppRootPanel from './AppRootPanel.vue'
import DesktopSettings from './DesktopSettings.vue'
import GameBackupSettings from './GameBackupSettings.vue'
import ImportStorageModeSetting from './ImportStorageModeSetting.vue'
import SettingsTransferPanel from './SettingsTransferPanel.vue'
import {
  backupLibrary,
  getRelocateStatus,
  patchSystemSettings,
  prepareRestore,
  relocateData,
  releaseRelocation,
  type RelocateStatus,
  type SettingsView,
} from '@/infrastructure/http/settings'
import { backfillThumbnails } from '@/infrastructure/http/photos'
import { useLibraryStore } from '@/application/stores/library'
import { formatBytes } from '@/domain/format'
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
  idle: t('idle' /* i18n: 空闲 */),
  preparing: t('preparing2' /* i18n: 准备中 */),
  copying: t('copying2' /* i18n: 复制中 */),
  rewriting: t('rewritingPaths' /* i18n: 改写路径 */),
  done: t('done' /* i18n: 完成 */),
  error: t('failed' /* i18n: 失败 */),
}
const paths = computed(() => {
  const sys = props.view?.system
  if (!sys) return []
  return Object.entries(SYSTEM_SETTING_PATH_MAP).map(([key, label]) => ({
    key,
    label,
    path: String(sys[key as keyof SettingsView['system']] ?? ''),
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
  if (!status?.totalBytes) return null
  return Math.min(100, Math.round((status.copiedBytes / status.totalBytes) * 100))
})
const relocateDetail = computed(() => {
  const status = relocateStatus.value
  if (!status) return t('preparing3' /* i18n: 准备中… */)
  const parts = [PHASE_LABEL[status.phase] ?? status.phase]
  if (status.totalBytes) {
    parts.push(`${formatBytes(status.copiedBytes)} / ${formatBytes(status.totalBytes)}`)
  }
  const name = status.current?.split(/[\\/]/).pop()
  if (name) parts.push(name)
  return parts.join(' · ')
})
function stopPolling(timer: number | null): void {
  if (timer !== null) window.clearInterval(timer)
  if (pollTimer === timer) pollTimer = null
}
async function migrateDataDir(): Promise<void> {
  const api = window.electron
  if (!api?.selectDirectory) {
    notify.toast.error(t('folderSelectionIsNotAvailableIn' /* i18n: 当前环境不能选择文件夹 */))
    return
  }
  if (appRoot.value) {
    notify.toast.info(
      t('migrationIsNotSupportedUnderA2' /* i18n: 统一根目录下不支持迁移；请先关闭统一根目录 */),
    )
    return
  }
  const target = await api.selectDirectory()
  if (!target) return
  const confirmed = await notify.confirm({
    title: t('migrateDataDirectory' /* i18n: 迁移数据目录 */),
    content:
      t(
        'theDatabaseLibraryBackupsAndModels' /* i18n: 将把数据库、资源库、备份与模型复制到 {name1}。 */,
        {
          name1: target,
        },
      ) +
      t(
        'theDestinationFolderMustBeEmpty' /* i18n: 目标文件夹必须为空；过程中请勿导入或关闭应用。 */,
      ) +
      t('aRestartIsRequiredWhenDone' /* i18n: 完成后需要重启，旧数据会保留在原位置。 */),
    positiveText: t('startMigration' /* i18n: 开始迁移 */),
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
  let releaseToken: string | null | undefined
  try {
    const result = await relocateData(target)
    releaseToken = result.releaseToken
    stopPolling(timer)
    const saved = await api.setDataRoot?.(result.dataRoot)
    if (!saved || !saved.ok) {
      const reason =
        saved && !saved.ok
          ? saved.message
          : t('thisVersionDoesNotSupportWriting' /* i18n: 当前版本不支持写入数据目录配置 */)
      notify.toast.warning(
        t(
          'dataWasCopiedToName1But' /* i18n: 数据已复制到 {name1}，但记录新位置失败：{name2}。请查看日志后手动处理。 */,
          {
            name1: result.dataRoot,
            name2: reason,
          },
        ),
      )
      return
    }
    releaseToken = null
    const restart = await notify.confirm({
      title: t('migrationComplete' /* i18n: 迁移完成 */),
      content: t(
        'dataWasCopiedToName1And' /* i18n: 数据已复制到 {name1}，重启应用后生效。现在重启？ */,
        {
          name1: result.dataRoot,
        },
      ),
      positiveText: t('restartNow' /* i18n: 立即重启 */),
      negativeText: t('later' /* i18n: 稍后 */),
    })
    if (restart) await api.relaunch()
    else
      notify.toast.warning(
        t('migrationWaitingToSwitch' /* i18n: 迁移完成，旧库已暂停写入。请重启以切换到新目录。 */),
      )
  } catch (error) {
    notify.fromError(error, {
      context: t('migrateDataDirectory' /* i18n: 迁移数据目录 */),
    })
  } finally {
    if (releaseToken) {
      try {
        await releaseRelocation(releaseToken)
      } catch (error) {
        notify.fromError(error)
      }
    }
    stopPolling(timer)
    relocating.value = false
  }
}
onBeforeUnmount(() => stopPolling(pollTimer))
async function changeSystemPath(item: { key: string; path: string; label: string }): Promise<void> {
  const api = window.electron
  if (!api?.selectDirectory) {
    notify.toast.error(t('folderSelectionIsNotAvailableIn' /* i18n: 当前环境不能选择文件夹 */))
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
    notify.toast.success(t('saved' /* i18n: 已保存 */))
  } catch (error) {
    notify.fromError(error, {
      context: t('saveSystemPaths' /* i18n: 保存系统路径 */),
    })
  }
}
async function openDir(path: string): Promise<void> {
  const api = window.electron
  if (!api?.openAny) {
    notify.toast.error(t('cannotOpenFolderInThisEnvironment' /* i18n: 当前环境不能打开文件夹 */))
    return
  }
  const result = await api.openAny(path)
  if (!result.ok)
    notify.fromError(new Error(result.message), {
      context: t('openFolder' /* i18n: 打开文件夹 */),
    })
}
async function doBackup(): Promise<void> {
  backing.value = true
  try {
    const result = await backupLibrary()
    notify.toast.success(
      t('backedUpToName1' /* i18n: 已备份到 {name1} */, {
        name1: result.path,
      }),
    )
  } catch (error) {
    notify.fromError(error, {
      context: t('backUpLibrary' /* i18n: 备份资源库 */),
    })
  } finally {
    backing.value = false
  }
}
async function doRepairThumbnails(): Promise<void> {
  if (
    !(await notify.confirm({
      title: t('rebuildThumbnails' /* i18n: 重建缩略图 */),
      content: t(
        'imageThumbnailsWillBeRebuiltWith' /* i18n: 将重建图片缩略图，照片较多时可能需要几分钟。继续？ */,
      ),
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
      t(
        'thumbnailsCompleteFixedName1SkippedName2' /* i18n: 缩略图完成：修复 {name1}，跳过 {name2}，失败 {name3} */,
        {
          name1: result.repaired,
          name2: result.skipped,
          name3: result.failed,
        },
      ),
    )
  } catch (error) {
    notify.fromError(error, {
      context: t('rebuildThumbnails' /* i18n: 重建缩略图 */),
    })
  } finally {
    thumbRepairing.value = false
  }
}
async function doRestore(): Promise<void> {
  const files = await window.electron?.selectFiles([
    {
      name: t('fileExplorerBackup' /* i18n: 资源管理器备份 */),
      extensions: ['zip'],
    },
  ])
  const path = files?.[0]
  if (!path) return
  if (
    !(await notify.confirm({
      title: t('restoreBackup' /* i18n: 恢复备份 */),
      content: t(
        'restoringReplacesTheCurrentDatabaseAnd' /* i18n: 恢复会替换当前数据库和图片，并在完成后重启应用。继续？ */,
      ),
    }))
  )
    return
  restoring.value = true
  try {
    await prepareRestore(path)
    notify.toast.success(
      t('backupValidatedTheAppWillRestart' /* i18n: 备份已校验，应用即将重启并恢复 */),
    )
    if (window.electron?.relaunch) {
      await window.electron.relaunch()
    } else {
      notify.toast.warning(t('pleaseRestartTheAppManuallyTo' /* i18n: 请手动重启应用以完成恢复 */))
    }
  } catch (error) {
    notify.fromError(error, {
      context: t('preparingToRestoreBackup' /* i18n: 准备恢复备份 */),
    })
  } finally {
    restoring.value = false
  }
}
</script>

<style scoped lang="less">
.sys-paths__file {
  display: none;
}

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
