import { ref, watch } from 'vue'

import { notify } from '@/application/notify'
import { t } from '@/i18n'
import {
  backupGameSaves,
  deleteGameSave,
  detectGame,
  getGameConfig,
  launchGame,
  listGameSaves,
  putGameConfig,
  restoreGameSave,
  type GameConfig,
  type GameConfigInput,
  type GameDetection,
  type GameSaveBackup,
} from '@/infrastructure/http'

export function useGameSaves(resourceId: () => number | null | undefined) {
  const config = ref<GameConfig | null>(null)
  const backups = ref<GameSaveBackup[]>([])
  const backupDirectory = ref('')
  const loading = ref(false)
  const busy = ref(false)
  const error = ref('')

  async function load(): Promise<void> {
    const id = resourceId()
    if (id == null) return
    loading.value = true
    error.value = ''
    try {
      const [next, saves] = await Promise.all([getGameConfig(id), listGameSaves(id)])
      config.value = next
      backups.value = saves.items
      backupDirectory.value = saves.directory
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
      const item = await backupGameSaves(id)
      backups.value = [item, ...backups.value]
      notify.toast.success(t('gameBackupCreated' /* i18n: 存档备份已创建 */))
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
      const result = await restoreGameSave(id, name)
      notify.toast.success(
        result.preRestoreBackup
          ? t('gameRestoredWithBackup' /* i18n: 已恢复存档，并保留覆盖前备份 */)
          : t('gameRestored' /* i18n: 已恢复存档 */),
      )
      return true
    } catch (caught) {
      notify.fromError(caught, { context: t('restoreSave' /* i18n: 恢复存档 */) })
      return false
    } finally {
      busy.value = false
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

  return {
    config,
    backups,
    backupDirectory,
    loading,
    busy,
    error,
    load,
    save,
    backup,
    launch,
    detect,
    restore,
    remove,
  }
}

export type {
  GameConfig,
  GameConfigInput,
  GameDetection,
  GameLaunch,
  GameSaveBackup,
} from '@/infrastructure/http'
