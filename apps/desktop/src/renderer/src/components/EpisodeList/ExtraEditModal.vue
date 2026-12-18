<script setup lang="ts">
import { ref, watch } from 'vue'
import { NButton, NInput, NInputNumber, NModal } from 'naive-ui'
import { t } from '@/i18n'
import { notify } from '@/application/notify'
import { updateExtra } from '@/hooks/useEpisodeMaintenance'
import type { SeriesExtra } from '@/domain'

const props = defineProps<{
  show: boolean
  resourceId: number
  extra: SeriesExtra | null
}>()
const emit = defineEmits<{
  'update:show': [value: boolean]
  changed: []
}>()

const title = ref('')
const sortIndex = ref(0)
const busy = ref(false)

watch(
  () => props.extra,
  (extra) => {
    title.value = extra?.title ?? ''
    sortIndex.value = 0
  },
  { immediate: true },
)

async function save(): Promise<void> {
  if (!props.extra || busy.value) return
  busy.value = true
  try {
    await updateExtra(props.resourceId, props.extra.id ?? 0, {
      title: title.value.trim(),
      sort_index: sortIndex.value,
    })
    notify.toast.success(t('saved' /* i18n: 已保存 */))
    emit('update:show', false)
    emit('changed')
  } catch {
    notify.toast.error(t('operationFailed' /* i18n: 操作失败 */))
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <n-modal
    class="sm-dialog--sm"
    :show="show"
    preset="card"
    :title="t('editExtra' /* i18n: 编辑特典 */)"
    @update:show="emit('update:show', $event)"
  >
    <div class="extra-edit">
      <label>
        {{ t('extraTitle' /* i18n: 标题 */) }}
        <n-input v-model:value="title" :maxlength="200" />
      </label>
      <label>
        {{ t('extraSort' /* i18n: 排序 */) }}
        <n-input-number v-model:value="sortIndex" :min="0" :max="9999" />
      </label>
      <n-button type="primary" :loading="busy" @click="save">
        {{ t('save' /* i18n: 保存 */) }}
      </n-button>
    </div>
  </n-modal>
</template>

<style scoped lang="less">
.extra-edit {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
</style>
