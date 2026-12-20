<template>
  <section class="desktop-settings">
    <div>
      <span>{{ t('closeToTray' /* i18n: 关闭窗口时收起到托盘 */) }}</span>
      <n-switch
        :value="settings?.closeToTray"
        :disabled="busy || !settings?.trayAvailable"
        @update:value="(v) => set('closeToTray', v)"
      />
    </div>
    <div>
      <span>{{ t('startOnLogin' /* i18n: 登录 Windows 时自动启动 */) }}</span>
      <n-switch
        :value="settings?.openAtLogin"
        :disabled="busy || !settings?.loginAvailable"
        @update:value="(v) => set('openAtLogin', v)"
      />
    </div>
    <small v-if="settings && !settings.loginAvailable">
      {{ t('loginInstalled' /* i18n: 自启动在 Windows 打包版本中可用 */) }}
    </small>
  </section>
</template>
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { NSwitch, useMessage } from 'naive-ui'
import { useI18n } from 'vue-i18n'
const { t } = useI18n(),
  message = useMessage()
const desktop = window.electron?.desktop
const settings = ref<Awaited<ReturnType<typeof desktop.state>>>(),
  busy = ref(false)
async function set(key: 'openAtLogin' | 'closeToTray', value: boolean) {
  busy.value = true
  try {
    settings.value = await desktop.set(key, value)
    if (settings.value[key] !== value)
      message.warning(t('desktopRejected' /* i18n: 系统未应用所选设置 */))
  } catch {
    message.error(t('operationFailed' /* i18n: 操作失败 */))
  } finally {
    busy.value = false
  }
}
onMounted(async () => {
  if (desktop)
    try {
      settings.value = await desktop.state()
    } catch {
      message.error(t('operationFailed' /* i18n: 操作失败 */))
    }
})
</script>
<style scoped>
.desktop-settings {
  display: grid;
  gap: 10px;
  margin-block: 16px;
}
.desktop-settings > div {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}
</style>
