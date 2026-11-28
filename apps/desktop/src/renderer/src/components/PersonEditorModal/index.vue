<template>
  <n-modal
    :show="show"
    preset="card"
    :title="person ? t('0a1811ea45dca13d') : t('2f7b0adfad858651')"
    style="width: 560px"
    :mask-closable="!busy"
    @update:show="(value: boolean) => $emit('update:show', value)"
  >
    <div class="person-editor">
      <n-input v-model:value="name" :placeholder="t('1b28441077bcb73a')" />
      <n-input v-model:value="aliasesText" :placeholder="t('d00055c57d000936')" />
      <n-input
        v-model:value="description"
        type="textarea"
        :autosize="{ minRows: 3, maxRows: 8 }"
        :placeholder="t('5f1bfb4314c0b66c')"
      />
      <n-select
        v-if="person && coverOptions.length"
        v-model:value="coverResourceId"
        clearable
        filterable
        :placeholder="t('53e039b637317ad5')"
        :options="coverOptions"
      />
      <div class="person-editor__actions">
        <n-button :disabled="busy" @click="$emit('update:show', false)">
          {{ t('76882f60d46d99d1') }}
        </n-button>
        <n-button type="primary" :loading="busy" :disabled="!name.trim()" @click="save">
          {{ t('9fe16103b2e338ac') }}
        </n-button>
      </div>
    </div>
  </n-modal>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, ref, watch } from 'vue'
import { NButton, NInput, NModal, NSelect } from 'naive-ui'
import { notify } from '@/application/notify'
import { createPerson, getResources, patchPerson } from '@/infrastructure/http'
import type { Person } from '@/domain'
const props = defineProps<{
  show: boolean
  person?: Person | null
}>()
const emit = defineEmits<{
  'update:show': [value: boolean]
  saved: [person: Person]
}>()
const name = ref('')
const aliasesText = ref('')
const description = ref('')
const coverResourceId = ref<number | null>(null)
const coverOptions = ref<
  {
    label: string
    value: number
  }[]
>([])
const busy = ref(false)
const person = computed(() => props.person ?? null)
function splitAliases(value: string): string[] {
  return value
    .split(/[,，、]/)
    .map((item) => item.trim())
    .filter(Boolean)
}
function reset(): void {
  const current = props.person
  name.value = current?.name ?? ''
  aliasesText.value = (current?.aliases ?? []).join(', ')
  description.value = current?.description ?? ''
  coverResourceId.value = current?.coverResourceId ?? null
}
async function loadCoverOptions(): Promise<void> {
  if (!props.person?.id) {
    coverOptions.value = []
    return
  }
  try {
    const page = await getResources({
      personIds: [props.person.id],
      status: 'active',
      limit: 80,
    })
    coverOptions.value = page.items.flatMap((item) =>
      item.id === undefined
        ? []
        : [
            {
              label:
                item.title ||
                t('50dc3c36ef49a34c', {
                  name1: item.id,
                }),
              value: item.id,
            },
          ],
    )
  } catch {
    coverOptions.value = []
  }
}
async function save(): Promise<void> {
  const title = name.value.trim()
  if (!title) return
  busy.value = true
  try {
    const body = {
      name: title,
      description: description.value.trim() || null,
      coverResourceId: coverResourceId.value,
      aliases: splitAliases(aliasesText.value),
    }
    const saved = props.person ? await patchPerson(props.person.id, body) : await createPerson(body)
    notify.toast.success(props.person ? t('61c56d4529296d2b') : t('5f767ba5326191f9'))
    emit('saved', saved)
    emit('update:show', false)
  } catch (error) {
    notify.fromError(error, {
      context: t('88c236e0ea28ad0b'),
    })
  } finally {
    busy.value = false
  }
}
watch(
  () => props.show,
  async (show) => {
    if (!show) return
    reset()
    await loadCoverOptions()
  },
)
</script>

<style scoped lang="less">
.person-editor {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.person-editor__actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  padding-top: 4px;
}
</style>
