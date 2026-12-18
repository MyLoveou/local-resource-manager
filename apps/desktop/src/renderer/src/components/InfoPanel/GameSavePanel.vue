<template>
  <section class="game-save">
    <div class="game-save__head">
      <span class="game-save__title">{{ t('gameConfigTitle' /* i18n: 存档与启动 */) }}</span>
      <div class="game-save__head-actions">
        <NButton size="tiny" quaternary :loading="busy" @click="runDetect">{{
          t('gameDetectEngine' /* i18n: 识别引擎 */)
        }}</NButton>
        <NButton size="tiny" quaternary :loading="loading" @click="load">{{
          t('refresh' /* i18n: 刷新 */)
        }}</NButton>
      </div>
    </div>

    <NAlert v-if="error" type="error" :bordered="false" class="game-save__alert">
      {{ error }}
    </NAlert>

    <div class="game-save__engine">
      <span>{{ t('gameEngine' /* i18n: 引擎 */) }}</span>
      <strong>{{ engineLabel || t('gameEngineUnknown' /* i18n: 未识别 */) }}</strong>
      <span v-if="detection" class="game-save__muted">
        {{ detection.engineLabel }} · {{ Math.round(detection.confidence * 100) }}%
      </span>
    </div>

    <GameDetectionHints
      v-if="detection"
      :detection="detection"
      :save-suggestions="saveSuggestions"
      :working-directory-suggestion="workingDirectorySuggestion"
      :launch-suggestions="launchSuggestions"
      @adopt-save-path="adoptSavePath"
      @adopt-working-directory="adoptWorkingDirectory"
      @adopt-launch="adoptLaunch"
      @adopt-all-save-paths="adoptAllSavePaths"
      @adopt-all-launches="adoptAllLaunches"
    />

    <div class="game-save__save-paths">
      <div class="game-save__launch-head">
        <span>{{ t('gameSavePaths' /* i18n: 存档目录 */) }}</span>
        <NButton
          v-if="savePaths.length"
          size="tiny"
          quaternary
          :disabled="!hasDirectoryPicker"
          :title="
            hasDirectoryPicker
              ? undefined
              : t('gamePathPickerUnavailable' /* i18n: 仅在桌面应用中可用 */)
          "
          @click="addSaveDirectory"
        >
          {{ t('gameAddSavePath' /* i18n: 添加存档目录… */) }}
        </NButton>
      </div>
      <ul v-if="savePaths.length" class="game-save__paths">
        <li v-for="(path, index) in savePaths" :key="index" class="game-save__path">
          <span class="game-save__path-text" :title="path">{{ path }}</span>
          <NTag
            v-if="knownPathExists.has(path)"
            size="tiny"
            :bordered="false"
            :type="knownPathExists.get(path) ? 'success' : 'warning'"
          >
            {{
              knownPathExists.get(path)
                ? t('gameSavePathExists' /* i18n: 存在 */)
                : t('gameSavePathMissing' /* i18n: 未找到 */)
            }}
          </NTag>
          <NButton size="tiny" quaternary type="error" @click="removeSavePath(index)">
            {{ t('gameSavePathRemove' /* i18n: 移除 */) }}
          </NButton>
        </li>
      </ul>
      <div v-else class="game-save__paths-empty">
        <p class="game-save__empty">{{ t('gameSavePathsEmpty' /* i18n: 还没有存档目录 */) }}</p>
        <NButton
          size="small"
          type="primary"
          :disabled="!hasDirectoryPicker"
          :title="
            hasDirectoryPicker
              ? undefined
              : t('gamePathPickerUnavailable' /* i18n: 仅在桌面应用中可用 */)
          "
          @click="addSaveDirectory"
        >
          {{ t('gameAddSavePath' /* i18n: 添加存档目录… */) }}
        </NButton>
      </div>
      <p v-if="savePathHint" class="game-save__hint">{{ savePathHint }}</p>
      <div class="game-save__manual">
        <NButton
          size="tiny"
          quaternary
          :aria-expanded="manualOpen"
          @click="manualOpen = !manualOpen"
        >
          {{ t('gameSavePathsManualToggle' /* i18n: 手动输入 */) }}
        </NButton>
        <template v-if="manualOpen">
          <NInput
            v-model:value="manualText"
            type="textarea"
            :rows="3"
            :placeholder="
              t('gameSavePathsHint' /* i18n: 每行一个绝对路径，例如 C:\Users\me\Saved Games\Game */)
            "
          />
          <NButton size="tiny" :disabled="!manualText.trim()" @click="addManualSavePaths">
            {{ t('gameSavePathsManualAdd' /* i18n: 添加到列表 */) }}
          </NButton>
        </template>
      </div>
    </div>

    <div class="game-save__row">
      <label class="game-save__field">
        <span>{{ t('gameLaunchArgs' /* i18n: 启动参数 */) }}</span>
        <NInput
          v-model:value="launchArgs"
          :placeholder="t('gameLaunchArgsHint' /* i18n: -windowed -dx11 */)"
        />
      </label>
      <div class="game-save__field">
        <span>{{ t('gameWorkingDirectory' /* i18n: 工作目录 */) }}</span>
        <PathPickerField
          v-model="workingDirectory"
          mode="directory"
          clearable
          :placeholder="t('gameWorkingDirectoryHint' /* i18n: 留空则使用启动项所在目录 */)"
        />
      </div>
    </div>

    <div class="game-save__launches">
      <div class="game-save__launch-head">
        <span>{{ t('gameLaunches' /* i18n: 启动项 */) }}</span>
        <NButton size="tiny" quaternary @click="addLaunch">{{
          t('addLaunch' /* i18n: 添加启动项 */)
        }}</NButton>
      </div>
      <div v-for="(item, index) in launches" :key="index" class="game-save__launch">
        <div class="game-save__launch-top">
          <NInput v-model:value="item.label" :placeholder="t('gameLaunchLabel' /* i18n: 名称 */)" />
          <NButton size="tiny" quaternary type="error" @click="launches.splice(index, 1)">
            {{ t('remove' /* i18n: 移出 */) }}
          </NButton>
        </div>
        <PathPickerField
          v-model="item.path"
          mode="file"
          :filters="launchFileFilters"
          :placeholder="t('gameLaunchPath' /* i18n: 可执行文件路径 */)"
        />
        <NInput v-model:value="item.args" :placeholder="t('gameLaunchArgs' /* i18n: 启动参数 */)" />
      </div>
    </div>

    <NCheckbox v-model:checked="autoBackup" class="game-save__auto">
      {{ t('gameAutoBackup' /* i18n: 启动前自动备份存档 */) }}
    </NCheckbox>
    <p class="game-save__auto-hint">
      {{
        t(
          'gameAutoBackupScheduleHint' /* i18n: 勾选后：启动前、进程退出后自动备份；运行中按设置间隔定时备份（0 关闭）。保留份数与间隔在 设置 → 系统 修改。 */,
        )
      }}
    </p>
    <GameBackupProgress
      v-if="activeJob || lastAutoJob"
      :active="activeJob"
      :last-auto="lastAutoJob"
      :cancelling="cancelling"
      @cancel="cancelJob"
    />

    <div class="game-save__actions">
      <NButton size="tiny" type="primary" :loading="busy" @click="saveConfig">
        {{ t('saveGameConfig' /* i18n: 保存配置 */) }}
      </NButton>
      <NButton
        size="tiny"
        :disabled="!launches.length || hasActiveJob"
        :loading="busy"
        @click="launch"
      >
        {{ t('launchGame' /* i18n: 启动游戏 */) }}
      </NButton>
      <NButton size="tiny" :loading="busy" :disabled="hasActiveJob" @click="createBackup">{{
        t('backupSaves' /* i18n: 备份存档 */)
      }}</NButton>
    </div>

    <div class="game-save__backups">
      <div class="game-save__launch-head">
        <span>{{ t('gameBackups' /* i18n: 存档备份 */) }}</span>
        <NButton size="tiny" quaternary :disabled="!backupDirectory" @click="openBackupFolder">
          {{ t('gameOpenBackupFolder' /* i18n: 打开备份目录 */) }}
        </NButton>
      </div>
      <div v-if="!backups.length" class="game-save__empty">
        {{ t('gameNoBackups' /* i18n: 还没有存档备份 */) }}
      </div>
      <div v-for="item in backups" :key="item.name" class="game-save__backup">
        <button type="button" class="game-save__backup-name" @click="openPath(item.path)">
          <span>{{ item.name }}</span>
          <span class="game-save__muted"
            >{{ formatSize(item.size) }} · {{ formatDate(item.createdAt) }}</span
          >
        </button>
        <div class="game-save__backup-actions">
          <NButton
            size="tiny"
            quaternary
            :disabled="busy || hasActiveJob"
            @click="restoreBackup(item)"
          >
            {{ t('restoreSave' /* i18n: 恢复存档 */) }}
          </NButton>
          <NButton
            size="tiny"
            quaternary
            type="error"
            :disabled="busy || hasActiveJob"
            @click="removeBackup(item)"
          >
            {{ t('deleteBackup' /* i18n: 删除备份 */) }}
          </NButton>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { NAlert, NButton, NCheckbox, NInput, NTag } from 'naive-ui'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { notify } from '@/application/notify'
import GameBackupProgress from '@/components/InfoPanel/GameBackupProgress.vue'
import GameDetectionHints from '@/components/InfoPanel/GameDetectionHints.vue'
import PathPickerField from '@/components/InfoPanel/PathPickerField.vue'
import { formatLocaleDateTime } from '@/domain/datetime'
import {
  LAUNCH_FILE_EXTENSIONS,
  MAX_SAVE_PATHS,
  fileNameFromPath,
  mergeSavePaths,
  missingSaveSuggestions,
  parseManualPaths,
} from '@/domain/gamePaths'
import {
  useGameSaves,
  type GameDetection,
  type GameLaunch,
  type GameSaveBackup,
} from '@/hooks/useGameSaves'

const props = defineProps<{ resourceId: number }>()
const { t } = useI18n()
const {
  config,
  backups,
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
  backup: createBackup,
  launch,
  detect,
  restore,
  cancelJob,
  remove,
} = useGameSaves(() => props.resourceId)

const savePaths = ref<string[]>([])
const manualOpen = ref(false)
const manualText = ref('')
const savePathHint = ref('')
const launchArgs = ref('')
const workingDirectory = ref('')
const launches = ref<GameLaunch[]>([])
const engine = ref('')
const engineLabel = ref('')
const autoBackup = ref(false)
const detection = ref<GameDetection | null>(null)
const hasDirectoryPicker = typeof window.electron?.selectDirectory === 'function'
const launchFileFilters = computed(() => [
  { name: t('gameLaunchFileFilter' /* i18n: 游戏程序 */), extensions: [...LAUNCH_FILE_EXTENSIONS] },
])

const saveSuggestions = computed(() =>
  detection.value ? missingSaveSuggestions(savePaths.value, detection.value.savePaths) : [],
)
const workingDirectorySuggestion = computed(() => {
  const candidate = detection.value?.workingDirectory.trim() ?? ''
  return candidate && candidate !== workingDirectory.value.trim() ? candidate : ''
})
const launchSuggestions = computed(() => {
  const value = detection.value
  if (!value) return []
  const taken = new Set(launches.value.map((item) => item.path.trim()).filter(Boolean))
  const seen = new Set<string>()
  return value.launchCandidates.filter((item) => {
    const path = item.path.trim()
    if (!path || taken.has(path) || seen.has(path)) return false
    seen.add(path)
    return true
  })
})
const knownPathExists = computed(() => {
  const exists = new Map<string, boolean>()
  for (const item of detection.value?.savePaths ?? []) exists.set(item.path, item.exists)
  return exists
})

watch(
  config,
  (value) => {
    if (!value) return
    savePaths.value = [...value.savePaths]
    launchArgs.value = value.launchArgs
    workingDirectory.value = value.workingDirectory
    launches.value = value.launches.map((item) => ({ ...item }))
    engine.value = value.engine
    engineLabel.value = value.engineLabel
    autoBackup.value = value.autoBackup
    savePathHint.value = ''
  },
  { immediate: true },
)

function addSavePaths(added: readonly string[]): number {
  const result = mergeSavePaths(savePaths.value, added)
  savePaths.value = result.list
  if (result.overflow > 0) {
    savePathHint.value = t('gameSavePathLimit' /* i18n: 最多添加 {max} 个存档目录 */, {
      max: MAX_SAVE_PATHS,
    })
  } else if (result.duplicates > 0) {
    savePathHint.value = t('gameSavePathDuplicate' /* i18n: 该目录已在列表中 */)
  } else {
    savePathHint.value = ''
  }
  return result.added
}

async function addSaveDirectory(): Promise<void> {
  const api = window.electron
  if (typeof api?.selectDirectory !== 'function') return
  try {
    const selected = await api.selectDirectory()
    if (!selected) return
    addSavePaths([selected])
  } catch (caught) {
    notify.fromError(caught, { context: t('gameAddSavePath' /* i18n: 添加存档目录… */) })
  }
}

function addManualSavePaths(): void {
  const paths = parseManualPaths(manualText.value)
  if (!paths.length) return
  if (addSavePaths(paths) > 0) manualText.value = ''
}

function removeSavePath(index: number): void {
  savePaths.value = savePaths.value.filter((_, itemIndex) => itemIndex !== index)
  savePathHint.value = ''
}

function adoptSavePath(path: string): void {
  addSavePaths([path])
}

function adoptAllSavePaths(): void {
  addSavePaths(saveSuggestions.value.map((item) => item.path))
}

function adoptAllLaunches(): void {
  for (const candidate of launchSuggestions.value) adoptLaunch(candidate)
}

function adoptWorkingDirectory(path: string): void {
  workingDirectory.value = path
}

function adoptLaunch(candidate: GameLaunch): void {
  const path = candidate.path.trim()
  if (!path || launches.value.some((item) => item.path.trim() === path)) return
  launches.value.push({
    label: candidate.label.trim() || fileNameFromPath(path),
    path,
    args: candidate.args ?? '',
  })
}

function addLaunch(): void {
  launches.value.push({ label: '', path: '', args: '' })
}

async function saveConfig(): Promise<void> {
  await save({
    savePaths: [...savePaths.value],
    launchArgs: launchArgs.value.trim(),
    workingDirectory: workingDirectory.value.trim(),
    launches: launches.value
      .map((item) => ({ label: item.label.trim(), path: item.path.trim(), args: item.args.trim() }))
      .filter((item) => item.path),
    engine: engine.value,
    engineLabel: engineLabel.value,
    autoBackup: autoBackup.value,
  })
}

async function runDetect(): Promise<void> {
  const result = await detect()
  if (!result) return
  detection.value = result
  if (result.engine && result.engine !== 'unknown') {
    engine.value = result.engine
    engineLabel.value = result.engineLabel
  }
  if (result.engine === 'unknown') {
    notify.toast.warning(t('gameDetectUnknown' /* i18n: 未识别出游戏引擎，请手动配置 */))
  }
}

async function restoreBackup(item: GameSaveBackup): Promise<void> {
  const confirmed = await notify.confirm({
    title: t('restoreSave' /* i18n: 恢复存档 */),
    content: t(
      'gameRestoreConfirm' /* i18n: 恢复会用备份覆盖当前存档，并在覆盖前再备份一次。是否继续？ */,
    ),
    positiveText: t('restoreSave' /* i18n: 恢复存档 */),
  })
  if (!confirmed) return
  await restore(item.name)
}

async function removeBackup(item: GameSaveBackup): Promise<void> {
  const confirmed = await notify.confirm({
    title: t('deleteBackup' /* i18n: 删除备份 */),
    content: item.name,
    level: 'error',
    positiveText: t('delete' /* i18n: 删除 */),
  })
  if (confirmed) await remove(item.name)
}

function formatSize(size: number): string {
  if (size >= 1024 * 1024) return `${(size / 1024 / 1024).toFixed(1)} MB`
  if (size >= 1024) return `${Math.round(size / 1024)} KB`
  return `${size} B`
}

function formatDate(value: string): string {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : formatLocaleDateTime(date)
}

function openBackupFolder(): void {
  if (backupDirectory.value) openPath(backupDirectory.value)
}

function openPath(path: string): void {
  window.electron?.openPath(path)
}
</script>

<style scoped>
.game-save {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
  margin-top: var(--sm-space-3);
  padding-top: var(--sm-space-3);
  border-top: 1px solid var(--sm-color-border);
}

.game-save__head,
.game-save__launch-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sm-space-2);
}

.game-save__head-actions {
  display: flex;
  align-items: center;
  gap: var(--sm-space-1);
}

.game-save__engine {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}

.game-save__engine strong {
  color: var(--sm-color-text);
  font-weight: 600;
}

.game-save__muted {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}

.game-save__title,
.game-save__launch-head > span:first-child {
  font-size: var(--sm-font-sm);
  font-weight: 600;
  color: var(--sm-color-text);
}

.game-save__field {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}

.game-save__row {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
}

.game-save__save-paths,
.game-save__launches,
.game-save__backups {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
}

.game-save__paths {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
  margin: 0;
  padding: 0;
  list-style: none;
}

.game-save__paths-empty {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sm-space-1);
}

.game-save__path {
  display: flex;
  align-items: flex-start;
  gap: var(--sm-space-1);
  min-width: 0;
}

.game-save__path-text {
  flex: 1;
  min-width: 0;
  color: var(--sm-color-text);
  font-size: var(--sm-font-xs);
  line-height: var(--sm-line-base);
  overflow-wrap: anywhere;
  word-break: break-word;
}

.game-save__path > .n-tag,
.game-save__path > .n-button {
  flex-shrink: 0;
}

.game-save__hint {
  color: var(--sm-color-warning);
  font-size: var(--sm-font-xs);
}

.game-save__manual {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sm-space-1);
}

.game-save__manual :deep(.n-input) {
  width: 100%;
}

.game-save__launch {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
  padding-bottom: var(--sm-space-1);
  border-bottom: 1px solid var(--sm-color-border);
}

.game-save__launch-top {
  display: flex;
  align-items: center;
  gap: var(--sm-space-1);
}

.game-save__launch-top :deep(.n-input) {
  flex: 1;
  min-width: 0;
}

.game-save__auto {
  font-size: var(--sm-font-xs);
}

.game-save__auto-hint {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  line-height: var(--sm-line-base);
}

.game-save__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sm-space-1);
}

.game-save__backup {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sm-space-2);
  padding: var(--sm-space-1) 0;
  border-bottom: 1px solid var(--sm-color-border);
}

.game-save__backup-name {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--sm-color-text);
  font-size: var(--sm-font-xs);
  text-align: left;
  cursor: pointer;
}

.game-save__backup-name:hover {
  color: var(--sm-color-primary);
}

.game-save__backup-actions {
  display: flex;
  flex-shrink: 0;
  gap: var(--sm-space-1);
}

.game-save__empty {
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}

.game-save__alert {
  font-size: var(--sm-font-xs);
}
</style>
