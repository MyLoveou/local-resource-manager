<template>
  <n-modal
    class="sm-dialog--md"
    :show="show"
    preset="card"
    :title="isEditing ? t(copy.editTitle) : t(copy.createTitle)"
    :mask-closable="!busy"
    @update:show="(value: boolean) => $emit('update:show', value)"
  >
    <div class="entity-editor">
      <n-input v-model:value="name" :placeholder="t(copy.name)" />
      <n-input
        v-if="isCharacter"
        v-model:value="workName"
        :placeholder="t('workCanCreateNew' /* i18n: 所属作品（可新建） */)"
      />
      <n-input
        v-model:value="aliasesText"
        :placeholder="t('aliasesCommaSeparated' /* i18n: 别名，用逗号分隔 */)"
      />
      <n-input
        v-model:value="description"
        type="textarea"
        :autosize="{ minRows: 3, maxRows: 8 }"
        :placeholder="t('description' /* i18n: 简介 */)"
      />
      <n-select
        v-if="isEditing && coverOptions.length"
        v-model:value="coverResourceId"
        clearable
        filterable
        :placeholder="
          t('coverOptionalDefaultsToTheMost' /* i18n: 封面（可选，默认取最近关联资源） */)
        "
        :options="coverOptions"
      />
      <p v-if="isCharacter && !isEditing" class="entity-editor__hint">
        {{
          t(
            'theCoverDefaultsToTheMost' /* i18n: 封面会默认使用该角色最近关联的图片；关联资源后可在编辑中选择封面。 */,
          )
        }}
      </p>
      <div class="entity-editor__actions">
        <n-button :disabled="busy" @click="$emit('update:show', false)">
          {{ t('cancel' /* i18n: 取消 */) }}
        </n-button>
        <n-button type="primary" :loading="busy" :disabled="!name.trim()" @click="onSave">
          {{ t('save' /* i18n: 保存 */) }}
        </n-button>
      </div>
    </div>
  </n-modal>
</template>

<script setup lang="ts">
import { computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NModal, NSelect } from 'naive-ui'
import { ENTITY_COPY, useEntityEditorForm, type EntityDraft } from '@/hooks/useEntityEditor'
import type { Character, Person } from '@/domain'

const props = defineProps<{
  show: boolean
  kind: 'character' | 'person'
  entity?: EntityDraft | null
}>()

const emit = defineEmits<{
  'update:show': [value: boolean]
  saved: [entity: Character | Person]
}>()

const { t } = useI18n()

const {
  name,
  workName,
  aliasesText,
  description,
  coverResourceId,
  coverOptions,
  busy,
  isCharacter,
  isEditing,
  reset,
  loadCoverOptions,
  save,
} = useEntityEditorForm({
  kind: props.kind,
  entity: () => props.entity ?? null,
})

const copy = computed(() => ENTITY_COPY[props.kind])

async function onSave(): Promise<void> {
  const saved = await save()
  if (!saved) return
  emit('saved', saved)
  emit('update:show', false)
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
.entity-editor {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.entity-editor__hint {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: 11px;
}

.entity-editor__actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  padding-top: 4px;
}
</style>
