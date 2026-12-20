<script setup lang="ts">
import { ref, watch } from 'vue'
import { NButton, NInput, NModal } from 'naive-ui'
import { t } from '@/i18n'
import { useAuthorProfile } from '@/hooks/useAuthorProfile'
import { notify } from '@/application/notify'
import { mapHttpError } from '@/application/notify/mapHttpError'

const props = defineProps<{
  show: boolean
  name: string
  bio: string
  avatarUrl: string
  links: string[]
}>()

const emit = defineEmits<{
  'update:show': [value: boolean]
  saved: []
}>()

const formBio = ref('')
const formAvatarUrl = ref('')
const linksText = ref('')
const saving = ref(false)
const { save } = useAuthorProfile()

watch(
  () => props.show,
  (open) => {
    if (!open) return
    formBio.value = props.bio
    formAvatarUrl.value = props.avatarUrl
    linksText.value = props.links.join('\n')
  },
)

async function submit(): Promise<void> {
  if (!props.name || saving.value) return
  saving.value = true
  try {
    const links = linksText.value
      .split('\n')
      .map((item) => item.trim())
      .filter(Boolean)
    await save(props.name, {
      bio: formBio.value,
      avatarUrl: formAvatarUrl.value,
      links,
    })
    notify.toast.success(t('authorProfileSaved' /* i18n: 作者资料已保存 */))
    emit('saved')
    emit('update:show', false)
  } catch (cause) {
    notify.toast.error(mapHttpError(cause).description ?? '')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <n-modal
    class="sm-dialog--sm"
    :show="show"
    preset="card"
    :title="t('authorProfile' /* i18n: 作者资料 */)"
    @update:show="emit('update:show', $event)"
  >
    <div class="author-profile-form">
      <label class="author-profile-form__field">
        <span>{{ t('authorAvatar' /* i18n: 头像地址 */) }}</span>
        <n-input v-model:value="formAvatarUrl" placeholder="https://..." />
      </label>
      <label class="author-profile-form__field">
        <span>{{ t('authorBio' /* i18n: 简介 */) }}</span>
        <n-input
          v-model:value="formBio"
          type="textarea"
          :autosize="{ minRows: 4, maxRows: 8 }"
          :placeholder="t('authorBioPlaceholder' /* i18n: 介绍一下这位作者 */)"
        />
      </label>
      <label class="author-profile-form__field">
        <span>{{ t('authorLinks' /* i18n: 链接（每行一个） */) }}</span>
        <n-input
          v-model:value="linksText"
          type="textarea"
          :autosize="{ minRows: 2, maxRows: 6 }"
          placeholder="https://..."
        />
      </label>
    </div>
    <template #footer>
      <div class="author-profile-form__actions">
        <n-button quaternary @click="emit('update:show', false)">
          {{ t('cancel' /* i18n: 取消 */) }}
        </n-button>
        <n-button type="primary" :loading="saving" @click="submit">
          {{ t('save' /* i18n: 保存 */) }}
        </n-button>
      </div>
    </template>
  </n-modal>
</template>

<style scoped>
.author-profile-form {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-3);
}

.author-profile-form__field {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}

.author-profile-form__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--sm-space-2);
}
</style>
