<template>
  <n-modal
    :show="show"
    preset="card"
    :title="title"
    style="width: 460px"
    :mask-closable="!busy"
    @update:show="(value: boolean) => emit('update:show', value)"
  >
    <div class="timeline-note-form">
      <n-input
        v-model:value="form.title"
        :placeholder="t('4389647d77c2291d')"
        :maxlength="200"
        :disabled="busy"
      />
      <n-input
        v-model:value="form.body"
        type="textarea"
        :rows="4"
        :placeholder="t('bf77904171de2fdd')"
        :maxlength="5000"
        :disabled="busy"
      />
      <n-input
        v-model:value="form.location"
        :placeholder="t('ffb31b251a0a806b')"
        :maxlength="200"
        :disabled="busy"
      />
      <p class="timeline-note-form__hint">
        {{ t('175861eb303d58b0') }}
      </p>
    </div>
    <template #footer>
      <div class="timeline-note-form__actions">
        <n-button v-if="note" size="small" type="error" ghost :disabled="busy" @click="remove">
          {{ t('defb1a66f6c5bb5f') }}
        </n-button>
        <span class="timeline-note-form__spacer" />
        <n-button size="small" :disabled="busy" @click="close">
          {{ t('76882f60d46d99d1') }}
        </n-button>
        <n-button size="small" type="primary" :loading="busy" @click="save">
          {{ t('9fe16103b2e338ac') }}
        </n-button>
      </div>
    </template>
  </n-modal>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, reactive, ref, watch } from 'vue'
import { NButton, NInput, NModal } from 'naive-ui'
import { notify } from '@/application/notify'
import {
  deleteDateNote,
  deleteSavedViewNote,
  upsertDateNote,
  upsertSavedViewNote,
  type TimelineNote,
} from '@/infrastructure/http'
const props = defineProps<{
  show: boolean
  date?: string | null
  savedViewId?: number | null
  note?: TimelineNote | null
}>()
const emit = defineEmits<{
  'update:show': [value: boolean]
  saved: [note: TimelineNote]
  deleted: []
}>()
const form = reactive({
  title: '',
  body: '',
  location: '',
})
const busy = ref(false)
const title = computed(() =>
  props.date
    ? t('4c8edb837e9e596a', {
        name1: props.date,
      })
    : t('4d2c0d6c759b1bb4'),
)
function reset(): void {
  form.title = props.note?.title ?? ''
  form.body = props.note?.body ?? ''
  form.location = props.note?.locationName ?? ''
}
watch(
  () => [props.show, props.note] as const,
  ([show]) => {
    if (show) reset()
  },
  {
    immediate: true,
  },
)
function close(): void {
  emit('update:show', false)
}
async function save(): Promise<void> {
  if (busy.value) return
  busy.value = true
  try {
    const body = {
      title: form.title,
      body: form.body,
      locationName: form.location,
    }
    const saved = props.date
      ? await upsertDateNote(props.date, body)
      : await upsertSavedViewNote(props.savedViewId as number, body)
    emit('saved', saved)
    emit('update:show', false)
    notify.toast.success(t('a758e4350de55278'))
  } catch (error) {
    notify.fromError(error, {
      context: t('eec1e6abf68885b5'),
    })
  } finally {
    busy.value = false
  }
}
async function remove(): Promise<void> {
  if (!props.note || busy.value) return
  busy.value = true
  try {
    if (props.date) await deleteDateNote(props.date)
    else if (props.savedViewId != null) await deleteSavedViewNote(props.savedViewId)
    emit('deleted')
    emit('update:show', false)
    notify.toast.success(t('10b1ec843ad6239c'))
  } catch (error) {
    notify.fromError(error, {
      context: t('defb1a66f6c5bb5f'),
    })
  } finally {
    busy.value = false
  }
}
</script>

<style scoped lang="less">
.timeline-note-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.timeline-note-form__hint {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: 12px;
}

.timeline-note-form__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.timeline-note-form__spacer {
  flex: 1;
}
</style>
