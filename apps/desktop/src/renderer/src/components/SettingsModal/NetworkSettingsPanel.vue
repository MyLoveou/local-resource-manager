<template>
  <p class="sm-hint">
    {{
      t(
        'networkSettingsHint' /* i18n: 代理仅影响后端刮削与下载；修改后立即生效，正在运行的任务不会自动重试。 */,
      )
    }}
  </p>
  <p v-if="envLocked" class="sm-hint sm-hint--warning">
    {{ t('networkSettingsLocked' /* i18n: 代理由环境变量锁定，不能在此修改 */) }}
  </p>
  <div class="settings-network">
    <div class="settings-network__row">
      <span class="settings-network__label">{{ t('proxyMode' /* i18n: 代理模式 */) }}</span>
      <n-select
        v-model:value="mode"
        class="settings-network__control"
        :options="modeOptions"
        :disabled="disabled"
      />
    </div>
    <div v-if="mode === 'manual'" class="settings-network__row">
      <span class="settings-network__label">{{ t('proxyAddress' /* i18n: 代理地址 */) }}</span>
      <n-input
        v-model:value="proxyUrl"
        class="settings-network__control"
        :disabled="disabled"
        placeholder="http://127.0.0.1:7890"
      />
    </div>
    <div class="settings-network__row">
      <span class="settings-network__label">{{ t('proxyBypass' /* i18n: 代理例外 */) }}</span>
      <n-input
        v-model:value="noProxy"
        class="settings-network__control"
        :disabled="disabled"
        placeholder="localhost,127.0.0.1"
      />
    </div>
    <p class="sm-hint">
      {{
        t('proxyBypassHint' /* i18n: 逗号分隔，支持域名、IP 与 CIDR；system 模式会读取系统代理。 */)
      }}
    </p>
  </div>
  <n-button size="small" type="primary" :loading="saving" :disabled="disabled" @click="save">
    {{ t('save' /* i18n: 保存 */) }}
  </n-button>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NSelect } from 'naive-ui'
import { notify } from '@/application/notify'
import { saveNetworkSettings, type SettingsView } from '@/hooks/useSettingsSave'

const props = defineProps<{ view: SettingsView | null; busy: boolean }>()
const emit = defineEmits<{ 'update:view': [value: SettingsView] }>()
const { t } = useI18n()

const mode = ref<'system' | 'manual' | 'off'>('system')
const proxyUrl = ref('')
const noProxy = ref('')
const saving = ref(false)
const envLocked = computed(() => props.view?.network.envLocked ?? false)
const disabled = computed(() => props.busy || saving.value || envLocked.value)
const modeOptions = computed(() => [
  { label: t('proxyModeSystem' /* i18n: 跟随系统 */), value: 'system' },
  { label: t('proxyModeManual' /* i18n: 手动代理 */), value: 'manual' },
  { label: t('proxyModeOff' /* i18n: 直连（不使用代理） */), value: 'off' },
])

watch(
  () => props.view,
  (view) => {
    mode.value = view?.network.mode ?? 'system'
    proxyUrl.value = view?.network.proxyUrl ?? ''
    noProxy.value = view?.network.noProxy ?? ''
  },
  { immediate: true },
)

async function save(): Promise<void> {
  if (mode.value === 'manual' && !proxyUrl.value.trim()) {
    notify.toast.warning(t('proxyAddressRequired' /* i18n: 手动代理需要填写地址 */))
    return
  }
  saving.value = true
  try {
    emit(
      'update:view',
      await saveNetworkSettings({
        mode: mode.value,
        proxyUrl: proxyUrl.value.trim(),
        noProxy: noProxy.value.trim(),
      }),
    )
    notify.toast.success(t('saved' /* i18n: 已保存 */))
  } catch (error) {
    notify.fromError(error, { context: t('saveProxySettings' /* i18n: 保存代理设置 */) })
  } finally {
    saving.value = false
  }
}
</script>

<style scoped lang="less">
.settings-network {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
  margin-bottom: var(--sm-space-3);
}

.settings-network__row {
  display: flex;
  align-items: center;
  gap: var(--sm-space-3);
}

.settings-network__label {
  flex: 0 0 84px;
  color: var(--sm-color-text-muted);
}

.settings-network__control {
  flex: 1;
}

.sm-hint--warning {
  color: var(--sm-color-warning);
}
</style>
