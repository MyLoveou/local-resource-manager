<template>
  <div class="game-backup-settings">
    <div class="game-backup-settings__title">
      {{ t('gameBackupPolicy' /* i18n: 游戏存档自动备份 */) }}
    </div>
    <div class="game-backup-settings__grid">
      <label class="game-backup-settings__field">
        <span>{{ t('gameBackupKeep' /* i18n: 自动备份保留份数 */) }}</span>
        <NInputNumber
          v-model:value="keep"
          size="small"
          :min="1"
          :max="100"
          :step="1"
          :precision="0"
        />
      </label>
      <label class="game-backup-settings__field">
        <span>{{ t('gameBackupIntervalMinutes' /* i18n: 定时备份间隔（分钟） */) }}</span>
        <NInputNumber
          v-model:value="interval"
          size="small"
          :min="0"
          :max="1440"
          :step="1"
          :precision="0"
        />
      </label>
    </div>
    <p class="game-backup-settings__hint">
      {{ t('gameBackupPolicyRangeHint' /* i18n: 保留 1–100 份；定时间隔 0–1440 分钟。 */) }}
    </p>
    <p class="game-backup-settings__hint">
      {{
        t(
          'gameBackupIntervalOffHint' /* i18n: 间隔设为 0 关闭定时备份；退出后备份不受影响。仅对勾选「自动备份」的游戏生效。 */,
        )
      }}
    </p>
    <div>
      <NButton size="small" type="primary" :loading="saving" @click="savePolicy">
        {{ t('gameBackupPolicySave' /* i18n: 保存备份策略 */) }}
      </NButton>
    </div>
  </div>
</template>

<script setup lang="ts">
import { NButton, NInputNumber } from 'naive-ui'
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { notify } from '@/application/notify'
import { clampGameBackupInterval, clampGameBackupKeep } from '@/domain/gameBackupJobs'
import { saveGameBackupSettings, type SettingsView } from '@/hooks/useSettingsSave'

const props = defineProps<{
  view: SettingsView | null
}>()
const emit = defineEmits<{
  'update:view': [SettingsView]
}>()
const { t } = useI18n()
const keep = ref<number | null>(20)
const interval = ref<number | null>(30)
const saving = ref(false)

watch(
  () => [props.view?.system.gameBackupKeep, props.view?.system.gameBackupIntervalMinutes] as const,
  ([nextKeep, nextInterval]) => {
    keep.value = clampGameBackupKeep(nextKeep)
    interval.value = clampGameBackupInterval(nextInterval)
  },
  { immediate: true },
)

async function savePolicy(): Promise<void> {
  saving.value = true
  try {
    const updated = await saveGameBackupSettings({
      gameBackupKeep: clampGameBackupKeep(keep.value),
      gameBackupIntervalMinutes: clampGameBackupInterval(interval.value),
    })
    keep.value = updated.system.gameBackupKeep
    interval.value = updated.system.gameBackupIntervalMinutes
    emit('update:view', updated)
    notify.toast.success(t('gameBackupPolicySaved' /* i18n: 备份策略已保存 */))
  } catch (error) {
    notify.fromError(error, { context: t('gameBackupPolicySave' /* i18n: 保存备份策略 */) })
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.game-backup-settings {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
  margin: var(--sm-space-3) 0;
  padding-top: var(--sm-space-3);
  border-top: 1px solid var(--sm-color-border);
}

.game-backup-settings__title {
  font-size: var(--sm-font-sm);
  font-weight: 600;
  color: var(--sm-color-text);
}

.game-backup-settings__grid {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sm-space-3);
}

.game-backup-settings__field {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
  flex: 1 1 160px;
  min-width: 0;
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}

.game-backup-settings__hint {
  margin: 0;
  font-size: var(--sm-font-xs);
  line-height: var(--sm-line-base);
  color: var(--sm-color-text-muted);
}
</style>
