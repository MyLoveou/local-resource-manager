<!-- eslint-disable vue/no-mutating-props -- draft 是共享工作副本，弹窗内直改后由父组件统一保存，属本仓既定约定 -->
<template>
  <n-modal
    :show="show"
    preset="card"
    :title="t('dbd00985e4728a20')"
    :style="{ width: '480px' }"
    :mask-closable="false"
    @update:show="onShow"
  >
    <div class="edit-resource">
      <img
        v-if="coverUrl"
        class="edit-resource__cover"
        :src="coverUrl"
        :alt="t('58f9578337079e9e')"
      />
      <n-button v-if="allowCover" size="small" @click="emit('pickCover')">
        {{ t('775482643ac7c28a') }}
      </n-button>
      <p v-if="allowCover && draft.pendingCoverPath" class="edit-resource__hint">
        {{ t('3e5677ac53809d19') }}
      </p>
      <label class="edit-resource__label">{{ t('0befa149e78b620c') }}</label>
      <n-input :value="draft.title" @update:value="draft.title = $event" />
      <label class="edit-resource__label">{{ t('a4f09ea4f62f5a54') }}</label>
      <n-input
        type="textarea"
        :autosize="{ minRows: 2, maxRows: 6 }"
        :value="draft.synopsis"
        @update:value="draft.synopsis = $event"
      />
      <label class="edit-resource__label">{{ t('816529efdb3e4800') }}</label>
      <n-input
        type="textarea"
        :autosize="{ minRows: 2, maxRows: 6 }"
        :value="draft.description"
        @update:value="draft.description = $event"
      />
      <label class="edit-resource__label">{{ t('770721a5f6b9060a') }}</label>
      <n-input
        :value="draft.author"
        :placeholder="t('a63e5fc489d51243')"
        @update:value="draft.author = $event"
      />
      <template v-if="showTakenAt">
        <label class="edit-resource__label">{{ t('14bb1e0803f257d7') }}</label>
        <input
          class="edit-resource__taken"
          type="datetime-local"
          :value="draft.takenAtLocal"
          @input="onTakenAtInput"
        />
      </template>
      <label class="edit-resource__label">{{ t('120c26acade4d7ef') }}</label>
      <n-rate
        allow-half
        :count="5"
        :value="draft.ratingStars"
        @update:value="draft.ratingStars = $event"
      />
      <label class="edit-resource__label">{{ t('f7bbdb0b25f2f1f2') }}</label>
      <n-select
        multiple
        filterable
        clearable
        :options="categoryOptions"
        :value="draft.categoryIds"
        @update:value="(value: number[]) => (draft.categoryIds = value ?? [])"
      />
      <label class="edit-resource__label">{{ t('d844536f3aa7e73c') }}</label>
      <div class="edit-resource__tags">
        <n-tag v-for="name in draft.tagNames" :key="name" closable @close="removeTag(name)">
          {{ name }}
        </n-tag>
        <n-input
          :value="draft.tagInput"
          :placeholder="t('8931d0905b77d263')"
          size="small"
          style="width: 140px"
          @update:value="draft.tagInput = $event"
          @keydown.enter.prevent="commitTagInput"
        />
      </div>
    </div>
    <template #footer>
      <n-space justify="end">
        <n-button @click="emit('cancel')">
          {{ t('76882f60d46d99d1') }}
        </n-button>
        <n-button type="primary" :loading="saving" @click="emit('save')">
          {{ t('9fe16103b2e338ac') }}
        </n-button>
      </n-space>
    </template>
  </n-modal>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

/* eslint-disable vue/no-mutating-props -- draft 是共享工作副本，弹窗内直改后由父组件统一保存，属本仓既定约定 */
import { NButton, NInput, NModal, NRate, NSelect, NSpace, NTag } from 'naive-ui'
import type { MetadataDraft } from '@/domain'

const props = defineProps<{
  show: boolean
  draft: MetadataDraft
  categoryOptions: { label: string; value: number }[]
  coverUrl: string
  saving: boolean
  allowCover: boolean
  showTakenAt?: boolean
}>()

const emit = defineEmits<{
  'update:show': [value: boolean]
  save: []
  cancel: []
  pickCover: []
}>()

function onShow(value: boolean): void {
  if (!value) {
    emit('cancel')
    return
  }
  emit('update:show', true)
}

function onTakenAtInput(event: Event): void {
  props.draft.takenAtLocal = (event.target as HTMLInputElement).value
}

function commitTagInput(): void {
  const text = props.draft.tagInput.trim()
  if (!text) return
  if (!props.draft.tagNames.includes(text)) {
    props.draft.tagNames.push(text)
  }
  props.draft.tagInput = ''
}

function removeTag(name: string): void {
  props.draft.tagNames = props.draft.tagNames.filter((item) => item !== name)
}
</script>

<style scoped lang="less">
.edit-resource {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}

.edit-resource__cover {
  display: block;
  width: 100%;
  max-width: 100%;
  max-height: 180px;
  object-fit: contain;
}

.edit-resource__hint {
  font-size: 12px;
  color: #6b7280;
  margin: 0;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.edit-resource__taken {
  width: 100%;
  max-width: 100%;
  box-sizing: border-box;
  padding: 6px 8px;
  font-size: 13px;
  border: 1px solid rgba(128, 128, 128, 0.3);
  border-radius: 3px;
}

.edit-resource__label {
  font-size: 12px;
  color: #6b7280;
}

.edit-resource__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
  min-width: 0;
}

.edit-resource__tags :deep(.n-tag) {
  max-width: 100%;
  height: auto;
  white-space: normal;
  overflow-wrap: anywhere;
}
</style>
