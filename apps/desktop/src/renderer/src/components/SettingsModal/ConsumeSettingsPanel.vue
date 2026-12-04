<template>
  <p class="sm-hint">
    {{
      t(
        'theCustomCommandIsSplitOn' /* i18n: 自定义命令按空格拆成参数，{path} 单独成一段，不要加引号。例如：mpv {path} */,
      )
    }}
  </p>
  <div v-for="row in channelRows" :key="row.type" class="settings-channel">
    <div class="settings-channel__label">{{ row.label }}</div>
    <n-select
      size="small"
      :value="channels[row.type]?.mode"
      :options="row.modes"
      :disabled="busy"
      @update:value="(value: ChannelMode) => setMode(row.type, value)"
    />
    <n-input
      v-if="channels[row.type]?.mode === 'command'"
      size="small"
      :value="channels[row.type]?.command ?? ''"
      :placeholder="t('programPath' /* i18n: 程序 {path} */)"
      :disabled="busy"
      @update:value="(value: string) => setCommand(row.type, value)"
    />
  </div>
  <n-button size="small" type="primary" :loading="busy" @click="save">
    {{ t('save' /* i18n: 保存 */) }}
  </n-button>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NSelect } from 'naive-ui'
import { notify } from '@/application/notify'
import {
  saveConsumeSettings,
  type ChannelMode,
  type ChannelSetting,
  type SettingsView,
} from '@/hooks/useSettingsSave'
import { TYPE_PROFILES } from '@/domain'

const props = defineProps<{ view: SettingsView | null; busy: boolean }>()
const emit = defineEmits<{ 'update:view': [value: SettingsView] }>()
const { t } = useI18n()

const channels = ref<Record<string, ChannelSetting>>({})
const saving = ref(false)
const busy = computed(() => props.busy || saving.value)
const MODE_LABEL: Record<ChannelMode, string> = {
  embedded: t('inlinePreview' /* i18n: 内嵌预览 */),
  system: t('systemDefault' /* i18n: 系统默认 */),
  command: t('customCommand' /* i18n: 自定义命令 */),
  workbench: t('workbench' /* i18n: 工作台 */),
}
const channelRows = computed(() =>
  TYPE_PROFILES.map((profile) => {
    const modes: ChannelMode[] =
      profile.type === 'work_directory'
        ? ['workbench', 'system', 'command']
        : ['embedded', 'system', 'command']
    return {
      type: profile.type,
      label: profile.label,
      modes: modes.map((value) => ({ value, label: MODE_LABEL[value] })),
    }
  }),
)

watch(
  () => props.view,
  (view) => {
    channels.value = { ...(view?.consume?.channels ?? {}) }
  },
  { immediate: true },
)

function setMode(type: string, mode: ChannelMode): void {
  const current = channels.value[type] ?? { mode, command: '' }
  channels.value = { ...channels.value, [type]: { ...current, mode } }
}
function setCommand(type: string, command: string): void {
  const current = channels.value[type] ?? { mode: 'command', command }
  channels.value = { ...channels.value, [type]: { ...current, command } }
}

async function save(): Promise<void> {
  saving.value = true
  try {
    emit('update:view', await saveConsumeSettings(channels.value))
    notify.toast.success(t('saved' /* i18n: 已保存 */))
  } catch (error) {
    notify.fromError(error, {
      context: t('savePlaybackChannel' /* i18n: 保存消费渠道 */),
    })
  } finally {
    saving.value = false
  }
}
</script>

<style scoped lang="less">
.settings-channel {
  display: grid;
  grid-template-columns: 120px 180px minmax(0, 1fr);
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.settings-channel__label {
  font-size: 13px;
  color: var(--sm-color-text);
}
</style>
