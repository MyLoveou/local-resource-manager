<template>
  <main class="sm-page workspace-page">
    <h1>{{ t('privateVault' /* i18n: 隐私库 */) }}</h1>
    <p>
      {{
        t(
          'vaultHint' /* i18n: 导入的副本独立加密，单文件上限 64 MiB。请保管好密码，遗忘后无法恢复。 */,
        )
      }}
    </p>
    <n-alert v-if="error" type="error">{{ error }}</n-alert>
    <form
      v-if="state === 'locked' || state === 'new'"
      class="workspace-form"
      @submit.prevent="run(unlock)"
    >
      <n-input
        v-model:value="password"
        type="password"
        :placeholder="t('vaultPass' /* i18n: 隐私库密码 */)"
        :maxlength="1024"
      />
      <n-input
        v-if="state === 'new'"
        v-model:value="confirm"
        type="password"
        :placeholder="t('vaultRepeat' /* i18n: 再次输入密码 */)"
      />
      <n-button
        type="primary"
        attr-type="submit"
        :loading="busy"
        :disabled="!password || (state === 'new' && (password.length < 8 || password !== confirm))"
      >
        {{
          state === 'new'
            ? t('vaultCreate' /* i18n: 创建隐私库（密码至少八位） */)
            : t('vaultUnlock' /* i18n: 解锁 */)
        }}
      </n-button>
    </form>
    <template v-if="state === 'open'">
      <n-space>
        <n-button type="primary" :loading="busy" @click="run(importFiles)">
          {{ t('vaultImport' /* i18n: 导入文件副本 */) }}
        </n-button>
        <n-button @click="vault.lock()">{{ t('vaultLock' /* i18n: 立即锁定 */) }}</n-button>
      </n-space>
      <n-list v-if="rows.length" bordered>
        <n-list-item v-for="row in rows" :key="row.id">
          {{ row.name }} · {{ (row.size / 1024).toFixed(1) }} KiB
          <template #suffix>
            <n-space>
              <n-button size="small" :disabled="busy" @click="run(() => vault.exportFile(row.id))">
                {{ t('vaultExport' /* i18n: 导出明文副本 */) }}
              </n-button>
              <n-popconfirm
                @positive-click="
                  run(async () => {
                    await vault.remove(row.id)
                    await refresh()
                  })
                "
              >
                <template #trigger>
                  <n-button size="small" :disabled="busy">
                    {{ t('delete' /* i18n: 删除 */) }}
                  </n-button>
                </template>
                {{ t('vaultRemove' /* i18n: 永久删除此加密副本？ */) }}
              </n-popconfirm>
            </n-space>
          </template>
        </n-list-item>
      </n-list>
      <n-empty v-else :description="t('vaultEmpty' /* i18n: 隐私库里还没有文件 */)" />
    </template>
  </main>
</template>
<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { NAlert, NButton, NEmpty, NInput, NList, NListItem, NPopconfirm, NSpace } from 'naive-ui'
const { t } = useI18n()
const vault = window.electron.vault
const state = ref<'new' | 'locked' | 'open' | 'loading'>('loading')
const rows = ref<Awaited<ReturnType<typeof vault.list>>>([])
const password = ref(''),
  confirm = ref(''),
  busy = ref(false),
  error = ref('')
let revision = 0
const off = vault.onLock(() => {
  revision++
  if (state.value !== 'new') state.value = 'locked'
  rows.value = []
  password.value = ''
  confirm.value = ''
  error.value = ''
})
async function refresh() {
  const current = revision
  const next = await vault.state()
  const entries = next === 'open' ? await vault.list() : []
  if (current === revision) {
    state.value = next
    rows.value = entries
  }
}
async function run(action: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await action()
  } catch {
    error.value = t(
      'vaultActionFailed' /* i18n: 操作失败，请检查文件、大小限制及隐私库锁定状态。 */,
    )
  } finally {
    busy.value = false
  }
}
async function unlock() {
  const ok = await vault.unlock(password.value, state.value === 'new')
  password.value = ''
  confirm.value = ''
  if (!ok) error.value = t('vaultBadPassword' /* i18n: 无法打开隐私库，请检查密码与文件。 */)
  await refresh()
}
async function importFiles() {
  try {
    await vault.importFiles()
  } finally {
    await refresh()
  }
}
onMounted(() => run(refresh))
onBeforeUnmount(() => {
  revision++
  off()
  void vault.lock()
})
</script>
<style src="../../assets/workspace-page.css"></style>
