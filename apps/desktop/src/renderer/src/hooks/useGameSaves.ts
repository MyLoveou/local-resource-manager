import { computed, onBeforeUnmount, ref, watch } from 'vue'

import { notify } from '@/application/notify'
import {
  isJobActive,
  latestAutoBackupJob,
  newlyFinishedJobs,
  shouldPollJobs,
} from '@/domain/gameBackupJobs'
import { t } from '@/i18n'
import {
  cancelGameBackupJob,
  deleteGameSave,
  detectGame,
  getGameConfig,
  launchGame,
  listGameBackupJobs,
  listGameSaves,
  putGameConfig,
  startGameBackupJob,
  startGameRestoreJob,
  type GameBackupJob,
  type GameConfig,
  type GameConfigInput,
  type GameDetection,
  type GameSaveBackup,
} from '@/infrastructure/http'

const POLL_MS = 600

export function useGameSaves(resourceId: () => number | null | undefined) {
  const config = ref<GameConfig | null>(null)
  const backups = ref<GameSaveBackup[]>([])
  const jobs = ref<GameBackupJob[]>([])
  const backupDirectory = ref('')
  const loading = ref(false)
  const busy = ref(false)
  const cancelling = ref(false)
  const error = ref('')

  let pollTimer: number | null = null
  let pollGeneration = 0

  const activeJob = computed<GameBackupJob | null>(() => jobs.value.find(isJobActive) ?? null)
  const lastAutoJob = computed<GameBackupJob | null>(() => latestAutoBackupJob(jobs.value))
  const hasActiveJob = computed(() => activeJob.value !== null)

  function stopPolling(): void {
    pollGeneration += 1
    if (pollTimer !== null) {
      window.clearInterval(pollTimer)
      pollTimer = null
    }
  }

  function upsertJob(job: GameBackupJob): void {
    const index = jobs.value.findIndex((item) => item.id === job.id)
    if (index >= 0) {
      const next = [...jobs.value]
      next[index] = job
      jobs.value = next
    } else {
      jobs.value = [job, ...jobs.value]
    }
  }

  function toastFinished(job: GameBackupJob): void {
    if (job.state === 'cancelled') {
      notify.toast.info(
        t(
          job.kind === 'restore'
            ? 'gameRestoreWasCancelled' /* i18n: 已取消恢复，原存档未变 */
            : 'gameBackupWasCancelled' /* i18n: 备份已取消 */,
        ),
      )
      return
    }
    if (job.state === 'failed') {
      const action =
        job.kind === 'restore'
          ? t('restoreSave' /* i18n: 恢复存档 */)
          : job.kind === 'auto'
            ? t('gameBackupJobAuto' /* i18n: 自动备份 */)
            : t('backupSaves' /* i18n: 备份存档 */)
      notify.toast.error(
        t('gameBackupJobFailed' /* i18n: {action}：{reason} */, {
          action,
          reason: job.error ?? '',
        }),
      )
      return
    }
    if (job.kind === 'restore') {
      notify.toast.success(
        t(
          job.preRestoreBackup
            ? 'gameRestoredWithBackup' /* i18n: 已恢复存档，并保留覆盖前备份 */
            : 'gameRestored' /* i18n: 已恢复存档 */,
        ),
      )
    } else if (job.kind === 'backup') {
      notify.toast.success(t('gameBackupCreated' /* i18n: 存档备份已创建 */))
    } else if (job.error) {
      notify.toast.warning(job.error)
    }
  }

  async function refreshBackups(id: number): Promise<void> {
    const saves = await listGameSaves(id)
    if (id !== resourceId()) return
    backups.value = saves.items
    backupDirectory.value = saves.directory
  }

  async function pollJobs(): Promise<void> {
    const id = resourceId()
    if (id == null) {
      stopPolling()
      return
    }
    const generation = pollGeneration
    try {
      const items = await listGameBackupJobs(id)
      if (generation !== pollGeneration || id !== resourceId()) return
      const previous = new Map(jobs.value.map((job) => [job.id, job.state]))
      jobs.value = items
      const finished = newlyFinishedJobs(previous, items)
      if (finished.length) {
        await refreshBackups(id).catch(() => undefined)
        for (const job of finished) toastFinished(job)
      }
      if (!shouldPollJobs(items)) stopPolling()
    } catch {
      // 轮询失败不刷错误提示；停止本次轮询，下次手动刷新/重开会重新判断活动任务。
      stopPolling()
    }
  }

  function startPolling(): void {
    if (pollTimer !== null) return
    const generation = pollGeneration
    pollTimer = window.setInterval(() => {
      if (generation !== pollGeneration) return
      void pollJobs()
    }, POLL_MS)
  }

  async function load(): Promise<void> {
    const id = resourceId()
    if (id == null) return
    stopPolling()
    loading.value = true
    error.value = ''
    try {
      const [next, saves, listedJobs] = await Promise.all([
        getGameConfig(id),
        listGameSaves(id),
        listGameBackupJobs(id),
      ])
      config.value = next
      backups.value = saves.items
      backupDirectory.value = saves.directory
      jobs.value = listedJobs
      if (shouldPollJobs(listedJobs)) startPolling()
    } catch (caught) {
      error.value = t('gameConfigLoadFailed' /* i18n: 游戏配置读取失败 */)
      notify.fromError(caught, { context: t('gameConfigTitle' /* i18n: 存档与启动 */) })
    } finally {
      loading.value = false
    }
  }

  async function save(input: GameConfigInput): Promise<boolean> {
    const id = resourceId()
    if (id == null) return false
    busy.value = true
    try {
      config.value = await putGameConfig(id, input)
      notify.toast.success(t('gameConfigSaved' /* i18n: 游戏配置已保存 */))
      return true
    } catch (caught) {
      notify.fromError(caught, { context: t('saveGameConfig' /* i18n: 保存配置 */) })
      return false
    } finally {
      busy.value = false
    }
  }

  async function backup(): Promise<void> {
    const id = resourceId()
    if (id == null) return
    busy.value = true
    try {
      const job = await startGameBackupJob(id)
      upsertJob(job)
      if (isJobActive(job)) startPolling()
    } catch (caught) {
      notify.fromError(caught, { context: t('backupSaves' /* i18n: 备份存档 */) })
    } finally {
      busy.value = false
    }
  }

  async function launch(): Promise<void> {
    const id = resourceId()
    if (id == null) return
    busy.value = true
    try {
      const result = await launchGame(id)
      if (result.backupError) {
        notify.toast.warning(
          t('gameBackupWarning' /* i18n: 游戏已启动，但自动备份异常：{reason} */, {
            reason: result.backupError,
          }),
        )
      } else {
        notify.toast.success(
          result.backup
            ? t('gameLaunchedWithBackup' /* i18n: 已自动备份存档并启动游戏 */)
            : t('gameLaunched' /* i18n: 已启动游戏 */),
        )
      }
    } catch (caught) {
      notify.fromError(caught, { context: t('launchGame' /* i18n: 启动游戏 */) })
    } finally {
      busy.value = false
    }
  }

  async function detect(): Promise<GameDetection | null> {
    const id = resourceId()
    if (id == null) return null
    busy.value = true
    try {
      return await detectGame(id)
    } catch (caught) {
      notify.fromError(caught, { context: t('gameDetectEngine' /* i18n: 识别引擎 */) })
      return null
    } finally {
      busy.value = false
    }
  }

  async function restore(name: string): Promise<boolean> {
    const id = resourceId()
    if (id == null) return false
    busy.value = true
    try {
      const job = await startGameRestoreJob(id, name)
      upsertJob(job)
      if (isJobActive(job)) startPolling()
      return true
    } catch (caught) {
      notify.fromError(caught, { context: t('restoreSave' /* i18n: 恢复存档 */) })
      return false
    } finally {
      busy.value = false
    }
  }

  async function cancelJob(jobId: string): Promise<void> {
    const id = resourceId()
    if (id == null) return
    cancelling.value = true
    try {
      const job = await cancelGameBackupJob(id, jobId)
      upsertJob(job)
      notify.toast.info(t('gameBackupCancelling' /* i18n: 正在取消… */))
    } catch (caught) {
      notify.fromError(caught, { context: t('gameBackupCancel' /* i18n: 取消 */) })
    } finally {
      cancelling.value = false
    }
  }

  async function remove(name: string): Promise<boolean> {
    const id = resourceId()
    if (id == null) return false
    busy.value = true
    try {
      await deleteGameSave(id, name)
      backups.value = backups.value.filter((item) => item.name !== name)
      notify.toast.success(t('gameBackupDeleted' /* i18n: 备份已删除 */))
      return true
    } catch (caught) {
      notify.fromError(caught, { context: t('deleteBackup' /* i18n: 删除备份 */) })
      return false
    } finally {
      busy.value = false
    }
  }

  watch(resourceId, () => void load(), { immediate: true })
  onBeforeUnmount(stopPolling)

  return {
    config,
    backups,
    jobs,
    backupDirectory,
    loading,
    busy,
    cancelling,
    error,
    activeJob,
    lastAutoJob,
    hasActiveJob,
    load,
    save,
    backup,
    launch,
    detect,
    restore,
    cancelJob,
    remove,
  }
}

export type {
  GameBackupJob,
  GameConfig,
  GameConfigInput,
  GameDetection,
  GameLaunch,
  GameSaveBackup,
} from '@/infrastructure/http'
