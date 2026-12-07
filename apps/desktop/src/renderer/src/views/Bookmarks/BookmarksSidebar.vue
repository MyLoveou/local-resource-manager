<template>
  <aside class="bookmarks-side">
    <div class="bookmarks-side__head">
      <n-button
        size="small"
        :type="folder === null ? 'primary' : 'default'"
        @click="emit('select', null)"
      >
        {{ t('allGroups' /* i18n: 全部 */) }}
      </n-button>
      <n-button
        size="small"
        quaternary
        :title="t('newGroup' /* i18n: 新建分组 */)"
        @click="emit('create')"
      >
        +
      </n-button>
    </div>
    <div v-if="folder" class="bookmarks-side__actions">
      <n-button size="tiny" quaternary @click="emit('rename')">
        {{ t('renameGroup' /* i18n: 重命名分组 */) }}
      </n-button>
      <n-button size="tiny" quaternary @click="emit('move')">
        {{ t('moveGroup' /* i18n: 移动分组 */) }}
      </n-button>
      <n-popconfirm @positive-click="emit('delete')">
        <template #trigger>
          <n-button size="tiny" quaternary type="error">
            {{ t('deleteGroup' /* i18n: 删除分组 */) }}
          </n-button>
        </template>
        {{ t('deleteGroupHint' /* i18n: 只删除分组，组内书签会移到未分组 */) }}
      </n-popconfirm>
    </div>
    <n-tree
      v-if="folderTree.length"
      block-line
      selectable
      :data="folderTree"
      :selected-keys="folder ? [folder] : []"
      :expanded-keys="expandedKeys"
      :render-label="renderTreeLabel"
      @update:expanded-keys="(keys: Array<string | number>) => emit('update:expandedKeys', keys)"
      @update:selected-keys="onSelectKeys"
    />
  </aside>
</template>

<script setup lang="ts">
import { h } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NPopconfirm, NTree } from 'naive-ui'
import type { BookmarkFolderNode } from '@/hooks/useBookmarks'

const { t } = useI18n()
defineProps<{
  folderTree: BookmarkFolderNode[]
  folder: string | null
  expandedKeys: string[]
}>()
const emit = defineEmits<{
  select: [path: string | null]
  create: []
  rename: []
  move: []
  delete: []
  'update:expandedKeys': [keys: Array<string | number>]
}>()
function onSelectKeys(keys: Array<string | number>): void {
  emit('select', keys.length ? String(keys[0]) : null)
}
function renderTreeLabel({
  option,
}: {
  option: { label?: unknown; count?: unknown }
}): ReturnType<typeof h> {
  const label = String(option.label ?? '')
  const count = Number(option.count ?? 0)
  return h('span', { class: 'bookmarks-tree-label' }, [
    h('span', { class: 'bookmarks-tree-icon', 'aria-hidden': 'true' }, '📁'),
    h('span', { class: 'bookmarks-tree-text' }, label),
    count ? h('span', { class: 'bookmarks-tree-count' }, String(count)) : null,
  ])
}
</script>

<style scoped lang="less">
.bookmarks-side {
  display: flex;
  flex-direction: column;
  gap: 8px;
  position: sticky;
  top: 12px;
}
.bookmarks-side__head {
  display: flex;
  align-items: center;
  gap: 4px;
}
.bookmarks-side__head > :first-child {
  flex: 1;
  justify-content: flex-start;
}
.bookmarks-side__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 2px;
  padding-bottom: 4px;
  border-bottom: 1px solid var(--sm-color-border);
}
.bookmarks-tree-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  width: 100%;
}
.bookmarks-tree-count {
  margin-left: auto;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  font-variant-numeric: tabular-nums;
}
.bookmarks-tree-icon {
  width: 16px;
  text-align: center;
  font-size: var(--sm-font-sm);
  line-height: 1;
}
.bookmarks-tree-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
