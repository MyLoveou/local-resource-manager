<template>
  <n-modal
    :show="show"
    preset="card"
    :title="character ? t('16100223a63ef503') : t('193cf0d5a3cc3aab')"
    style="width: 560px"
    :mask-closable="!busy"
    @update:show="(value: boolean) => $emit('update:show', value)"
  >
    <div class="character-editor">
      <n-input v-model:value="name" :placeholder="t('22b6cb45808a8ae7')" />
      <n-input v-model:value="workName" :placeholder="t('62ff58d6b38e47bf')" />
      <n-input v-model:value="aliasesText" :placeholder="t('d00055c57d000936')" />
      <n-input
        v-model:value="description"
        type="textarea"
        :autosize="{ minRows: 3, maxRows: 8 }"
        :placeholder="t('5f1bfb4314c0b66c')"
      />
      <n-select
        v-if="character && coverOptions.length"
        v-model:value="coverResourceId"
        clearable
        filterable
        :placeholder="t('53e039b637317ad5')"
        :options="coverOptions"
      />
      <p v-if="!character" class="character-editor__hint">
        {{ t('e0ab9d645aaef32b') }}
      </p>
      <div class="character-editor__actions">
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
import { createCharacter, getResources, patchCharacter } from '@/infrastructure/http'
import type { Character, Resource } from '@/domain'
const props = defineProps<{
  show: boolean
  character?: Character | null
}>()
const emit = defineEmits<{
  'update:show': [value: boolean]
  saved: [character: Character]
}>()
const name = ref('')
const workName = ref('')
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
const character = computed(() => props.character ?? null)
function splitAliases(value: string): string[] {
  return value
    .split(/[,，、]/)
    .map((item) => item.trim())
    .filter(Boolean)
}
function reset(): void {
  const current = props.character
  name.value = current?.name ?? ''
  workName.value = current?.workName ?? ''
  aliasesText.value = (current?.aliases ?? []).join(', ')
  description.value = current?.description ?? ''
  coverResourceId.value = current?.coverResourceId ?? null
}
async function loadCoverOptions(): Promise<void> {
  if (!props.character?.id) {
    coverOptions.value = []
    return
  }
  try {
    const page = await getResources({
      characterIds: [props.character.id],
      status: 'active',
      limit: 80,
    })
    coverOptions.value = page.items.flatMap((item: Resource) =>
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
      workName: workName.value.trim() || null,
      description: description.value.trim() || null,
      coverResourceId: coverResourceId.value,
      aliases: splitAliases(aliasesText.value),
    }
    const saved = props.character
      ? await patchCharacter(props.character.id, body)
      : await createCharacter(body)
    notify.toast.success(props.character ? t('b1708d105c440fe4') : t('8421eb38366fb172'))
    emit('saved', saved)
    emit('update:show', false)
  } catch (error) {
    notify.fromError(error, {
      context: t('26d16381ed3fa033'),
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
.character-editor {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.character-editor__hint {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: 11px;
}

.character-editor__actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  padding-top: 4px;
}
</style>
