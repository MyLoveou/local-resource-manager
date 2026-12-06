<template>
  <n-modal
    v-model:show="createOpen"
    preset="card"
    style="width: min(420px, 90vw)"
    :title="t('newGroup' /* i18n: 新建分组 */)"
  >
    <n-input
      :value="createName"
      maxlength="100"
      :placeholder="t('groupName' /* i18n: 分组名称 */)"
      @update:value="$emit('update:createName', $event)"
    />
    <template #footer>
      <n-space justify="end">
        <n-button @click="createOpen = false">{{ t('cancel' /* i18n: 取消 */) }}</n-button>
        <n-button type="primary" :disabled="!createName.trim()" @click="$emit('submitCreate')">
          {{ t('save' /* i18n: 保存 */) }}
        </n-button>
      </n-space>
    </template>
  </n-modal>

  <n-modal
    v-model:show="moveOpen"
    preset="card"
    style="width: min(420px, 90vw)"
    :title="t('moveGroup' /* i18n: 移动分组 */)"
  >
    <n-select
      :value="moveParent"
      :options="parentOptions"
      :placeholder="t('moveGroupHint' /* i18n: 选择新位置，留空移到根目录 */)"
      clearable
      @update:value="$emit('update:moveParent', $event ?? '')"
    />
    <template #footer>
      <n-space justify="end">
        <n-button @click="moveOpen = false">{{ t('cancel' /* i18n: 取消 */) }}</n-button>
        <n-button type="primary" @click="$emit('submitMove')">{{
          t('save' /* i18n: 保存 */)
        }}</n-button>
      </n-space>
    </template>
  </n-modal>

  <n-modal
    v-model:show="bookmarkOpen"
    preset="card"
    style="width: min(420px, 90vw)"
    :title="t('moveToGroup' /* i18n: 移动到分组 */)"
  >
    <n-select
      :value="bookmarkTarget"
      :options="targetOptions"
      :placeholder="t('moveToGroupHint' /* i18n: 选择目标分组 */)"
      @update:value="$emit('update:bookmarkTarget', $event)"
    />
    <template #footer>
      <n-space justify="end">
        <n-button @click="bookmarkOpen = false">{{ t('cancel' /* i18n: 取消 */) }}</n-button>
        <n-button type="primary" :loading="busy" @click="$emit('submitBookmarks')">
          {{ t('save' /* i18n: 保存 */) }}
        </n-button>
      </n-space>
    </template>
  </n-modal>
</template>

<script setup lang="ts">
import { NButton, NInput, NModal, NSelect, NSpace } from 'naive-ui'
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
const createOpen = defineModel<boolean>('createOpen', { required: true })
const moveOpen = defineModel<boolean>('moveOpen', { required: true })
const bookmarkOpen = defineModel<boolean>('bookmarkOpen', { required: true })
defineProps<{
  createName: string
  moveParent: string
  bookmarkTarget: string
  parentOptions: { label: string; value: string }[]
  targetOptions: { label: string; value: string }[]
  busy: boolean
}>()
defineEmits<{
  submitCreate: []
  submitMove: []
  submitBookmarks: []
  'update:createName': [value: string]
  'update:moveParent': [value: string]
  'update:bookmarkTarget': [value: string]
}>()
</script>
