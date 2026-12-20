<template>
  <section class="work-tree">
    <div class="work-tree__head">
      <span class="work-tree__title">{{ t('workTreeTitle' /* i18n: 文件 */) }}</span>
      <n-button size="tiny" quaternary :loading="loading" @click="reload">
        {{ t('refresh' /* i18n: 刷新 */) }}
      </n-button>
    </div>
    <div v-if="loading && !nodes.length" class="work-tree__state">
      <n-spin size="small" />
    </div>
    <p v-else-if="error" class="work-tree__state">
      {{ t('workTreeLoadFailed' /* i18n: 目录读取失败 */) }}
    </p>
    <n-empty
      v-else-if="!nodes.length"
      size="small"
      :description="t('workTreeEmpty' /* i18n: 目录为空 */)"
    />
    <n-tree
      v-else
      block-line
      :data="nodes"
      :selectable="true"
      :default-expand-all="false"
      @update:selected-keys="onSelect"
    />
    <p v-if="tree?.truncated" class="work-tree__state">
      {{ t('workTreeTruncated' /* i18n: 仅显示前 400 项 */) }}
    </p>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NEmpty, NSpin, NTree } from 'naive-ui'
import type { TreeOption } from 'naive-ui'
import { useI18n } from 'vue-i18n'
import { notify } from '@/application/notify'
import { useWorkDirectoryTree, type WorkTreeEntry } from '@/hooks/useWorkDirectoryTree'

const props = defineProps<{ resourceId: number }>()
const { t } = useI18n()
const { tree, loading, error, load } = useWorkDirectoryTree(() => props.resourceId)
const lookup = computed(() => {
  const map = new Map<string, WorkTreeEntry>()
  const walk = (items: WorkTreeEntry[]): void => {
    for (const item of items) {
      map.set(item.path, item)
      walk(item.children)
    }
  }
  walk(tree.value?.entries ?? [])
  return map
})
const nodes = computed<TreeOption[]>(() => (tree.value?.entries ?? []).map(toOption))

function formatSize(value?: number | null): string {
  if (value == null) return ''
  if (value < 1024) return `${value} B`
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`
  return `${(value / 1024 / 1024).toFixed(1)} MB`
}

function toOption(entry: WorkTreeEntry): TreeOption {
  const tail = entry.isDir ? '' : ` · ${formatSize(entry.size)}`
  return {
    key: entry.path,
    label: `${entry.isDir ? '📁' : '📄'} ${entry.name}${tail}`,
    isLeaf: !entry.isDir,
    children: entry.isDir ? entry.children.map(toOption) : undefined,
  }
}

function reload(): void {
  void load(props.resourceId)
}

async function onSelect(keys: Array<string | number>): Promise<void> {
  const key = keys[0]
  if (typeof key !== 'string') return
  const entry = lookup.value.get(key)
  if (!entry || entry.isDir) return
  localStorage.setItem(`work:last:${props.resourceId}`, entry.path)
  const historyKey = `work:recent:${props.resourceId}`
  let history: Array<{ name: string; path: string }> = []
  try {
    const raw = JSON.parse(localStorage.getItem(historyKey) ?? '[]')
    if (Array.isArray(raw)) {
      history = raw.filter(
        (item): item is { name: string; path: string } =>
          typeof item?.name === 'string' && typeof item?.path === 'string',
      )
    }
  } catch {
    history = []
  }
  history = [
    { name: entry.name, path: entry.path },
    ...history.filter((item) => item.path !== entry.path),
  ]
  localStorage.setItem(historyKey, JSON.stringify(history.slice(0, 10)))
  window.dispatchEvent(new CustomEvent('work:recent', { detail: props.resourceId }))
  const result = await window.electron?.openPath(entry.path)
  if (result && !result.ok) notify.toast.error(result.message)
}
</script>

<style scoped lang="less">
.work-tree {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-height: 0;
}

.work-tree__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}

.work-tree__title {
  font-weight: 600;
}

.work-tree__state {
  margin: 4px 0;
  padding: 6px 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}
</style>
