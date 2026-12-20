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
    <div
      v-if="folderTree.length"
      ref="treeRef"
      class="bookmarks-tree"
      role="tree"
      @keydown="handleTreeKeydown"
    >
      <div
        v-for="(row, rowIndex) in visibleRows"
        :key="row.node.key"
        class="bookmarks-tree__row"
        :style="{ paddingLeft: `${8 + row.depth * 14}px` }"
        role="treeitem"
        :aria-level="row.depth + 1"
        :aria-selected="folder === row.node.key"
        :aria-expanded="row.node.children?.length ? expandedSet.has(row.node.key) : undefined"
      >
        <button
          v-if="row.node.children?.length"
          type="button"
          class="bookmarks-tree__toggle"
          tabindex="-1"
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
          :data-tree-key="row.node.key"
          :tabindex="rowIndex === activeRowIndex ? 0 : -1"
          @focus="focusKey = row.node.key"
          @click="selectNode(row.node.key)"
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
import { computed, nextTick, ref } from 'vue'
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

const treeRef = ref<HTMLElement | null>(null)
const focusKey = ref<string | null>(null)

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

const activeRowIndex = computed(() => {
  const focused = visibleRows.value.findIndex((row) => row.node.key === focusKey.value)
  if (focused >= 0) return focused
  const selected = visibleRows.value.findIndex((row) => row.node.key === props.folder)
  return selected >= 0 ? selected : 0
})

function toggle(key: string): void {
  const next = new Set(expandedSet.value)
  if (next.has(key)) next.delete(key)
  else next.add(key)
  emit('update:expandedKeys', [...next])
}

function selectNode(key: string): void {
  focusKey.value = key
  emit('select', key)
}

function focusRow(index: number): void {
  const row = visibleRows.value[index]
  if (!row) return
  focusKey.value = row.node.key
  void nextTick(() => {
    treeRef.value?.querySelectorAll<HTMLElement>('.bookmarks-tree__item')[index]?.focus()
  })
}

function parentIndex(index: number): number {
  const depth = visibleRows.value[index]?.depth ?? 0
  for (let cursor = index - 1; cursor >= 0; cursor -= 1) {
    if (visibleRows.value[cursor].depth < depth) return cursor
  }
  return -1
}

function handleTreeKeydown(event: KeyboardEvent): void {
  const target = event.target as HTMLElement
  const item = target.closest<HTMLElement>('.bookmarks-tree__item')
  if (!item?.dataset.treeKey) return
  const index = visibleRows.value.findIndex((row) => row.node.key === item.dataset.treeKey)
  if (index < 0) return

  const row = visibleRows.value[index]
  const expanded = expandedSet.value.has(row.node.key)

  switch (event.key) {
    case 'ArrowDown':
      event.preventDefault()
      focusRow(Math.min(index + 1, visibleRows.value.length - 1))
      break
    case 'ArrowUp':
      event.preventDefault()
      focusRow(Math.max(index - 1, 0))
      break
    case 'Home':
      event.preventDefault()
      focusRow(0)
      break
    case 'End':
      event.preventDefault()
      focusRow(visibleRows.value.length - 1)
      break
    case 'ArrowRight':
      if (!row.node.children?.length) return
      event.preventDefault()
      if (!expanded) {
        toggle(row.node.key)
        focusRow(index + 1)
      } else {
        focusRow(index + 1)
      }
      break
    case 'ArrowLeft':
      if (row.node.children?.length && expanded) {
        event.preventDefault()
        toggle(row.node.key)
      } else {
        event.preventDefault()
        const parent = parentIndex(index)
        if (parent >= 0) focusRow(parent)
      }
      break
  }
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
