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

    <NAlert v-if="detection" type="info" :bordered="false" class="game-save__alert">
      <div>
        {{ detection.evidence.join('；') || t('gameDetectNoEvidence' /* i18n: 没有识别证据 */) }}
      </div>
      <div v-if="detection.notes.length" class="game-save__muted">
        {{ detection.notes.join('；') }}
      </div>
      <NButton size="tiny" class="game-save__apply" @click="applyDetection">{{
        t('gameApplyDetection' /* i18n: 应用识别结果 */)
      }}</NButton>
    </NAlert>

    <label class="game-save__field">
      <span>{{ t('gameSavePaths' /* i18n: 存档目录 */) }}</span>
      <NInput
        v-model:value="pathsText"
        type="textarea"
        :rows="3"
        :placeholder="
          t('gameSavePathsHint' /* i18n: 每行一个绝对路径，例如 C:\Users\me\Saved Games\Game */)
        "
      />
    </label>

    <div class="game-save__row">
      <label class="game-save__field">
        <span>{{ t('gameLaunchArgs' /* i18n: 启动参数 */) }}</span>
        <NInput
          v-model:value="launchArgs"
          :placeholder="t('gameLaunchArgsHint' /* i18n: -windowed -dx11 */)"
        />
      </label>
      <label class="game-save__field">
        <span>{{ t('gameWorkingDirectory' /* i18n: 工作目录 */) }}</span>
        <NInput
          v-model:value="workingDirectory"
          :placeholder="t('gameWorkingDirectoryHint' /* i18n: 留空则使用启动项所在目录 */)"
        />
      </label>
    </div>

    <div class="game-save__launches">
      <div class="game-save__launch-head">
        <span>{{ t('gameLaunches' /* i18n: 启动项 */) }}</span>
        <NButton size="tiny" quaternary @click="addLaunch">{{
          t('addLaunch' /* i18n: 添加启动项 */)
        }}</NButton>
      </div>
      <div v-for="(item, index) in launches" :key="index" class="game-save__launch">
        <NInput v-model:value="item.label" :placeholder="t('gameLaunchLabel' /* i18n: 名称 */)" />
        <NInput
          v-model:value="item.path"
          :placeholder="t('gameLaunchPath' /* i18n: 可执行文件路径 */)"
        />
        <NInput v-model:value="item.args" :placeholder="t('gameLaunchArgs' /* i18n: 启动参数 */)" />
        <NButton size="tiny" quaternary type="error" @click="launches.splice(index, 1)">
          {{ t('remove' /* i18n: 移出 */) }}
        </NButton>
      </div>
    </div>

    <NCheckbox v-model:checked="autoBackup" class="game-save__auto">
      {{ t('gameAutoBackup' /* i18n: 启动前自动备份存档 */) }}
    </NCheckbox>

    <div class="game-save__actions">
      <NButton size="tiny" type="primary" :loading="busy" @click="saveConfig">
        {{ t('saveGameConfig' /* i18n: 保存配置 */) }}
      </NButton>
      <NButton size="tiny" :disabled="!launches.length" :loading="busy" @click="launch">
        {{ t('launchGame' /* i18n: 启动游戏 */) }}
      </NButton>
      <NButton size="tiny" :loading="busy" @click="createBackup">{{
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
          <NButton size="tiny" quaternary :disabled="busy" @click="restoreBackup(item)">
            {{ t('restoreSave' /* i18n: 恢复存档 */) }}
          </NButton>
          <NButton size="tiny" quaternary type="error" :disabled="busy" @click="removeBackup(item)">
            {{ t('deleteBackup' /* i18n: 删除备份 */) }}
          </NButton>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { NAlert, NButton, NCheckbox, NInput } from 'naive-ui'
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { notify } from '@/application/notify'
import { formatLocaleDateTime } from '@/domain/datetime'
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
  error,
  load,
  save,
  backup: createBackup,
  launch,
  detect,
  restore,
  remove,
} = useGameSaves(() => props.resourceId)

const pathsText = ref('')
const launchArgs = ref('')
const workingDirectory = ref('')
const launches = ref<GameLaunch[]>([])
const engine = ref('')
const engineLabel = ref('')
const autoBackup = ref(false)
const detection = ref<GameDetection | null>(null)

watch(
  config,
  (value) => {
    if (!value) return
    pathsText.value = value.savePaths.join('\n')
    launchArgs.value = value.launchArgs
    workingDirectory.value = value.workingDirectory
    launches.value = value.launches.map((item) => ({ ...item }))
    engine.value = value.engine
    engineLabel.value = value.engineLabel
    autoBackup.value = value.autoBackup
  },
  { immediate: true },
)

function addLaunch(): void {
  launches.value.push({ label: '', path: '', args: '' })
}

async function saveConfig(): Promise<void> {
  await save({
    savePaths: pathsText.value
      .split('\n')
      .map((line) => line.trim())
      .filter(Boolean),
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
  if (result.engine === 'unknown') {
    notify.toast.warning(t('gameDetectUnknown' /* i18n: 未识别出游戏引擎，请手动配置 */))
  }
}

function applyDetection(): void {
  const value = detection.value
  if (!value) return
  const paths = value.savePaths.filter((item) => item.exists).map((item) => item.path)
  pathsText.value = (paths.length ? paths : value.savePaths.map((item) => item.path)).join('\n')
  launchArgs.value = ''
  workingDirectory.value = value.workingDirectory
  launches.value = value.launchCandidates.map((item) => ({ ...item }))
  engine.value = value.engine === 'unknown' ? '' : value.engine
  engineLabel.value = value.engine === 'unknown' ? '' : value.engineLabel
  notify.toast.success(t('gameDetectionApplied' /* i18n: 已填入识别结果，请保存配置 */))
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
  if (await restore(item.name)) await load()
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

.game-save__apply {
  margin-top: var(--sm-space-1);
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
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--sm-space-2);
}

.game-save__launches,
.game-save__backups {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
}

.game-save__launch {
  display: grid;
  grid-template-columns: 72px 1fr 1fr auto;
  gap: var(--sm-space-1);
  align-items: center;
}

.game-save__auto {
  font-size: var(--sm-font-xs);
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

@media (max-width: 720px) {
  .game-save__row,
  .game-save__launch {
    grid-template-columns: 1fr;
  }
}
</style>
