<template>
  <main class="vault-page" :class="{ 'vault-page--browse': privacy.unlocked }">
    <!-- 锁定态：居中卡片（设置密码 / 解锁） -->
    <section v-if="!privacy.unlocked" class="vault-center">
      <n-card class="vault-card" :bordered="false">
        <h1 class="vault-card__title">{{ title }}</h1>
        <p class="vault-card__hint">{{ hint }}</p>
        <n-alert v-if="error" class="vault-card__error" type="error" :bordered="false">
          {{ error }}
        </n-alert>
        <form class="vault-form" @submit.prevent="submit">
          <n-input
            v-model:value="password"
            type="password"
            show-password-on="click"
            :maxlength="128"
            :placeholder="t('privacyPassword' /* i18n: 密码 */)"
            :disabled="busy"
          />
          <n-input
            v-if="!privacy.configured"
            v-model:value="confirm"
            type="password"
            show-password-on="click"
            :maxlength="128"
            :placeholder="t('privacyPasswordConfirm' /* i18n: 再次输入密码 */)"
            :disabled="busy"
          />
          <n-button block type="primary" attr-type="submit" :loading="busy" :disabled="!canSubmit">
            {{ actionLabel }}
          </n-button>
        </form>
        <p class="vault-card__foot">{{ footHint }}</p>
      </n-card>
    </section>
    <!-- 解锁态：隐藏内容回到原库，这里只提供集中查看与取消隐藏 -->
    <template v-else>
      <header class="vault-header">
        <div class="vault-header__text">
          <h1 class="vault-header__title">{{ t('privateVault' /* i18n: 隐私库 */) }}</h1>
          <p class="vault-header__hint">
            {{
              t(
                'privacyUnlockedHint' /* i18n: 已解锁：隐藏内容已回到原库，空闲 30 分钟自动锁定。 */,
              )
            }}
          </p>
        </div>
        <n-button size="small" type="warning" ghost :loading="busy" @click="lockNow">
          {{ t('privacyLock' /* i18n: 立即锁定 */) }}
        </n-button>
      </header>
      <ResourceBrowser
        class="vault-browser"
        private
        :empty-hint="
          t('privacyEmpty' /* i18n: 隐私库里还没有内容：在任意库中多选资源后点「移入隐私库」。 */)
        "
      />
    </template>
  </main>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NAlert, NButton, NCard, NInput } from 'naive-ui'
import { isAxiosError } from 'axios'
import { usePrivacyVault } from '@/hooks/usePrivacyVault'
import ResourceBrowser from '@/components/ResourceBrowser/index.vue'

const { t } = useI18n()
const { privacy, refreshLibraries } = usePrivacyVault()
const password = ref('')
const confirm = ref('')
const busy = ref(false)
const error = ref('')

const MIN_PASSWORD = 6
const title = computed(() =>
  privacy.configured
    ? t('privacyUnlockTitle' /* i18n: 解锁隐私库 */)
    : t('privacySetTitle' /* i18n: 设置隐私密码 */),
)
const hint = computed(() =>
  privacy.configured
    ? t('privacyUnlockHint' /* i18n: 输入隐私密码，解锁后隐藏的内容回到各个库中。 */)
    : t(
        'privacySetHint' /* i18n: 隐私库用来隐藏已导入的内容：锁定后它们从各库中消失，解锁后回到原库原位置。 */,
      ),
)
const footHint = computed(() =>
  privacy.configured
    ? t('privacyForgotHint' /* i18n: 密码忘记后无法查看隐藏内容，请妥善保管。 */)
    : t('privacySetFootHint' /* i18n: 密码只用于本机解锁，不会上传。 */),
)
const actionLabel = computed(() =>
  privacy.configured
    ? t('privacyUnlock' /* i18n: 解锁 */)
    : t('privacySetAction' /* i18n: 设置密码并解锁 */),
)
const canSubmit = computed(() => {
  if (busy.value) return false
  if (!privacy.configured) {
    return (
      password.value.length >= MIN_PASSWORD &&
      password.value.length <= 128 &&
      password.value === confirm.value
    )
  }
  return password.value.length > 0
})

/** 失败原因按后端状态码区分：403 密码错，409 未配置 */
function messageFor(err: unknown): string {
  const status = isAxiosError(err) ? err.response?.status : undefined
  if (status === 403) return t('privacyBadPassword' /* i18n: 密码不正确 */)
  if (status === 409) return t('privacyNotConfigured' /* i18n: 尚未设置隐私密码 */)
  if (status === 422) return t('privacyPasswordTooShort' /* i18n: 密码至少 6 位 */)
  return t('privacyRequestFailed' /* i18n: 操作失败，请稍后重试。 */)
}

async function submit(): Promise<void> {
  if (busy.value || !canSubmit.value) return
  busy.value = true
  error.value = ''
  try {
    if (privacy.configured) await privacy.unlock(password.value)
    else await privacy.changePassword(password.value)
    password.value = ''
    confirm.value = ''
    refreshLibraries()
  } catch (err) {
    error.value = messageFor(err)
  } finally {
    busy.value = false
  }
}

async function lockNow(): Promise<void> {
  if (busy.value) return
  busy.value = true
  try {
    await privacy.lock()
    refreshLibraries()
  } catch (err) {
    error.value = messageFor(err)
  } finally {
    busy.value = false
  }
  password.value = ''
  confirm.value = ''
}

onMounted(() => void privacy.refresh())
// 解锁超时或后端重启后，页面回到解锁表单
watch(
  () => privacy.unlocked,
  (unlocked) => {
    if (!unlocked) {
      password.value = ''
      confirm.value = ''
    }
  },
)
</script>

<style scoped lang="less">
.vault-page {
  box-sizing: border-box;
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-4);
  padding: var(--sm-space-6) clamp(var(--sm-space-4), 3vw, 42px);
  overflow: auto;
}
.vault-center {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: var(--sm-space-4) 0;
}
.vault-card {
  width: min(420px, 100%);
  border-radius: var(--sm-radius-lg);
  box-shadow: var(--sm-shadow-card);
  background: var(--sm-color-bg-surface);
}
.vault-card__title {
  margin: 0 0 var(--sm-space-2);
  font-size: var(--sm-font-xl);
  line-height: var(--sm-line-tight);
  text-align: center;
  color: var(--sm-color-text);
}
.vault-card__hint {
  margin: 0 0 var(--sm-space-4);
  font-size: var(--sm-font-base);
  line-height: var(--sm-line-base);
  text-align: center;
  color: var(--sm-color-text-muted);
}
.vault-card__error {
  margin-bottom: var(--sm-space-3);
}
.vault-form {
  display: grid;
  gap: var(--sm-space-3);
}
.vault-card__foot {
  margin: var(--sm-space-4) 0 0;
  font-size: var(--sm-font-sm);
  line-height: var(--sm-line-base);
  text-align: center;
  color: var(--sm-color-text-muted);
}
.vault-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--sm-space-4);
}
.vault-header__title {
  margin: 0;
  font-size: var(--sm-font-xl);
  color: var(--sm-color-text);
}
.vault-header__hint {
  margin: var(--sm-space-1) 0 0;
  font-size: var(--sm-font-base);
  color: var(--sm-color-text-muted);
}
.vault-header__text {
  min-width: 0;
}
.vault-browser {
  flex: 1;
  min-height: 0;
}
</style>
