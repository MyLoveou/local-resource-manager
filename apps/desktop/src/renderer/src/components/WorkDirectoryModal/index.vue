<template>
  <n-modal
    v-model:show="show"
    class="sm-dialog--sm"
    preset="card"
    :title="t('addWorkDirectory' /* i18n: 添加工作目录 */)"
    :mask-closable="!busy"
    :close-on-esc="!busy"
  >
    <div class="work-directory-form">
      <div class="work-directory-form__row">
        <n-input
          v-model:value="path"
          class="work-directory-form__input"
          :placeholder="t('workDirectoryPathPlaceholder' /* i18n: 输入文件夹的绝对路径 */)"
          :disabled="busy"
          clearable
          @keydown.enter.prevent="submit"
        />
        <n-button :disabled="busy" @click="pickDirectory">
          {{ t('chooseDirectory' /* i18n: 选择目录… */) }}
        </n-button>
      </div>
      <p class="work-directory-form__hint">
        {{ t('workDirectoryPathHint' /* i18n: 只登记目录路径，目录内的文件不会被复制或扫描。 */) }}
      </p>
    </div>
    <template #footer>
      <div class="work-directory-form__actions">
        <n-button size="small" :disabled="busy" @click="close">
          {{ t('cancel' /* i18n: 取消 */) }}
        </n-button>
        <n-button
          size="small"
          type="primary"
          :loading="busy"
          :disabled="busy || !path.trim()"
          @click="submit"
        >
          {{ t('addWorkDirectory' /* i18n: 添加工作目录 */) }}
        </n-button>
      </div>
    </template>
  </n-modal>
</template>

<script setup lang="ts">
/**
 * 添加工作目录：可手动输入本地绝对路径，也可用系统目录选择器挑一个目录；
 * 后端校验目录存在后登记为 work_directory 资源。
 */
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NModal } from 'naive-ui'
import { notify } from '@/application/notify'
import { useLibraryStore } from '@/application/stores/library'
import { createWorkDirectory } from '@/infrastructure/http/workbench'

const { t } = useI18n()
const library = useLibraryStore()
const show = defineModel<boolean>('show', { default: false })
const path = ref('')
const busy = ref(false)

watch(show, (open) => {
  if (!open) return
  path.value = ''
  busy.value = false
})

function close(): void {
  if (busy.value) return
  show.value = false
}

/** 打开系统目录选择器；取消时保持输入框内容不变，不报错。 */
async function pickDirectory(): Promise<void> {
  if (busy.value) return
  const api = window.electron
  if (!api?.selectDirectory) {
    notify.toast.error(t('folderSelectionIsNotAvailableIn' /* i18n: 当前环境不能选择文件夹 */))
    return
  }
  try {
    const selected = await api.selectDirectory()
    if (!selected) return
    path.value = selected
  } catch (error) {
    notify.fromError(error, {
      context: t('openFolder' /* i18n: 打开文件夹 */),
    })
  }
}

async function submit(): Promise<void> {
  const value = path.value.trim()
  if (!value || busy.value) return
  busy.value = true
  try {
    await createWorkDirectory(value)
    notify.toast.success(t('workDirectoryAdded' /* i18n: 工作目录已添加 */))
    library.invalidate({
      resources: ['work_directory'],
      home: true,
    })
    show.value = false
  } catch (error) {
    notify.fromError(error, {
      context: t('addWorkDirectory' /* i18n: 添加工作目录 */),
    })
  } finally {
    busy.value = false
  }
}
</script>

<style scoped lang="less">
.work-directory-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.work-directory-form__row {
  display: flex;
  gap: 8px;
}

.work-directory-form__input {
  flex: 1;
  min-width: 0;
}

.work-directory-form__hint {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: 12px;
}

.work-directory-form__actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
</style>
