<template>
  <n-modal
    class="sm-dialog--md"
    :show="show"
    preset="card"
    :title="t('personProfile' /* i18n: 人物资料 */)"
    @update:show="emit('update:show', $event)"
  >
    <div class="profile-form">
      <label class="profile-form__field">
        <span>{{ t('authorAvatar' /* i18n: 头像地址 */) }}</span>
        <n-input v-model:value="form.avatarUrl" placeholder="https://…" />
      </label>
      <label class="profile-form__field">
        <span>{{ t('authorBio' /* i18n: 简介 */) }}</span>
        <n-input v-model:value="form.bio" type="textarea" :rows="5" />
      </label>
      <label class="profile-form__field">
        <span>{{ t('authorLinks' /* i18n: 链接（每行一个） */) }}</span>
        <n-input v-model:value="form.links" type="textarea" :rows="3" />
      </label>
    </div>
    <template #footer>
      <div class="profile-form__actions">
        <n-button @click="emit('update:show', false)">
          {{ t('cancel' /* i18n: 取消 */) }}
        </n-button>
        <n-button type="primary" :loading="saving" @click="save">
          {{ t('save' /* i18n: 保存 */) }}
        </n-button>
      </div>
    </template>
  </n-modal>
</template>

<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NModal } from 'naive-ui'
import { notify } from '@/application/notify'
import { usePersonProfile } from '@/hooks/usePersonProfile'

const props = defineProps<{ show: boolean; personId: number }>()
const emit = defineEmits<{ 'update:show': [value: boolean]; saved: [] }>()
const { t } = useI18n()
const { profile, load, save: persist } = usePersonProfile()

const saving = ref(false)
const form = reactive({ bio: '', avatarUrl: '', links: '' })

watch(
  () => props.show,
  async (value) => {
    if (!value || !props.personId) return
    await load(props.personId)
    form.bio = profile.value?.bio ?? ''
    form.avatarUrl = profile.value?.avatarUrl ?? ''
    form.links = (profile.value?.links ?? []).join('\n')
  },
)

async function save(): Promise<void> {
  if (!props.personId) return
  saving.value = true
  try {
    const saved = await persist(props.personId, {
      bio: form.bio,
      avatar_url: form.avatarUrl,
      links: form.links
        .split('\n')
        .map((item) => item.trim())
        .filter(Boolean),
    })
    if (!saved) {
      notify.toast.error(t('saveFailed' /* i18n: 保存失败 */))
      return
    }
    notify.toast.success(t('saved' /* i18n: 已保存 */))
    emit('saved')
    emit('update:show', false)
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.profile-form {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-3);
}
.profile-form__field {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}
.profile-form__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--sm-space-2);
}
</style>
