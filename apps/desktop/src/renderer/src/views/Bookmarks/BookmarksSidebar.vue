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
    <div v-if="folderTree.length" class="bookmarks-tree" role="tree">
      <div
        v-for="row in visibleRows"
        :key="row.node.key"
        class="bookmarks-tree__row"
        :style="{ paddingLeft: `${8 + row.depth * 14}px` }"
        role="treeitem"
        :aria-expanded="row.node.children?.length ? expandedSet.has(row.node.key) : undefined"
      >
        <button
          v-if="row.node.children?.length"
          type="button"
          class="bookmarks-tree__toggle"
          :aria-label="
            expandedSet.has(row.node.key)
              ? t('collapse' /* i18n: 收起 */)
              : t('expand' /* i18n: 展开 */)
          "
          @click.stop="toggle(row.node.key)"
        >
          {{ expandedSet.has(row.node.key) ? '▾' : '▸' }}
        </button>
        <span v-else class="bookmarks-tree__toggle bookmarks-tree__toggle--empty" />
        <button
          type="button"
          class="bookmarks-tree__item"
          :class="{ 'bookmarks-tree__item--active': folder === row.node.key }"
          @click="emit('select', row.node.key)"
        >
          <span class="bookmarks-tree-icon" aria-hidden="true">📁</span>
          <span class="bookmarks-tree-text">{{ row.node.label }}</span>
          <span v-if="row.node.count" class="bookmarks-tree-count">{{ row.node.count }}</span>
        </button>
      </div>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NPopconfirm } from 'naive-ui'
import type { BookmarkFolderNode } from '@/hooks/useBookmarks'

const { t } = useI18n()
const props = defineProps<{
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

interface VisibleRow {
  node: BookmarkFolderNode
  depth: number
}

const expandedSet = computed(() => new Set(props.expandedKeys))
const visibleRows = computed<VisibleRow[]>(() => {
  const rows: VisibleRow[] = []
  const walk = (nodes: BookmarkFolderNode[], depth: number): void => {
    for (const node of nodes) {
      rows.push({ node, depth })
      if (node.children?.length && expandedSet.value.has(node.key)) {
        walk(node.children, depth + 1)
      }
    }
  }
  walk(props.folderTree, 0)
  return rows
})

function toggle(key: string): void {
  const next = new Set(expandedSet.value)
  if (next.has(key)) next.delete(key)
  else next.add(key)
  emit('update:expandedKeys', [...next])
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
.bookmarks-tree {
  display: flex;
  flex-direction: column;
  gap: 1px;
}
.bookmarks-tree__row {
  display: flex;
  align-items: center;
  min-height: 30px;
  border-radius: 6px;
}
.bookmarks-tree__row:hover {
  background: var(--sm-color-bg-muted);
}
.bookmarks-tree__toggle {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 24px;
  flex: none;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  cursor: pointer;
}
.bookmarks-tree__toggle--empty {
  cursor: default;
}
.bookmarks-tree__item {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: 1;
  min-width: 0;
  height: 30px;
  padding: 0 8px 0 0;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: var(--sm-color-text);
  font-size: var(--sm-font-sm);
  text-align: left;
  cursor: pointer;
}
.bookmarks-tree__item--active {
  background: var(--sm-color-primary-soft);
  color: var(--sm-color-primary);
  box-shadow: inset 2px 0 0 var(--sm-color-primary);
}
.bookmarks-tree-icon {
  width: 16px;
  flex: none;
  text-align: center;
  font-size: var(--sm-font-sm);
  line-height: 1;
}
.bookmarks-tree-text {
  overflow: hidden;
  flex: 1;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.bookmarks-tree-count {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  font-variant-numeric: tabular-nums;
}
</style>
