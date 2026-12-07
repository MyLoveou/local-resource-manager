<template>
  <div class="bookmarks-selection">
    <span class="bookmarks-selection__count">
      {{ t('bookmarkSelectedCount' /* i18n: 已选 {count} 项 */, { count }) }}
    </span>
    <n-button size="small" @click="emit('move')">
      {{ t('moveToGroup' /* i18n: 移动到分组 */) }}
    </n-button>
    <n-popconfirm @positive-click="emit('remove')">
      <template #trigger>
        <n-button size="small" type="error" ghost>
          {{ t('deleteSelected' /* i18n: 删除选中 */) }}
        </n-button>
      </template>
      {{ t('bookmarkBatchRemove' /* i18n: 删除选中的 {count} 个书签？ */, { count }) }}
    </n-popconfirm>
    <n-button size="small" quaternary @click="emit('clear')">
      {{ t('duplicateClearSelection' /* i18n: 取消选择 */) }}
    </n-button>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { NButton, NPopconfirm } from 'naive-ui'

defineProps<{ count: number }>()
const emit = defineEmits<{ move: []; remove: []; clear: [] }>()
const { t } = useI18n()
</script>

<style scoped lang="less">
.bookmarks-selection {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-primary-soft);
}
.bookmarks-selection__count {
  margin-right: 4px;
  color: var(--sm-color-text);
  font-size: var(--sm-font-sm);
}
</style>
