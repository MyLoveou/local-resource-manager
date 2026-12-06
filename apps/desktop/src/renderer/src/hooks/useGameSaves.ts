import { ref, watch } from 'vue'

import { notify } from '@/application/notify'
import { t } from '@/i18n'
import {
  backupGameSaves,
  getGameConfig,
  launchGame,
  listGameSaves,
  putGameConfig,
  type GameConfig,
  type GameConfigInput,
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
      await launchGame(id)
      notify.toast.success(t('gameLaunched' /* i18n: 已启动游戏 */))
    } catch (caught) {
      notify.fromError(caught, { context: t('launchGame' /* i18n: 启动游戏 */) })
    } finally {
      busy.value = false
    }
  }

  watch(resourceId, () => void load(), { immediate: true })

  return { config, backups, backupDirectory, loading, busy, error, load, save, backup, launch }
}

export type { GameConfig, GameConfigInput, GameLaunch, GameSaveBackup } from '@/infrastructure/http'
