<template>
  <n-modal
    :show="show"
    preset="card"
    :title="t('6023645cad8de202')"
    style="width: 440px"
    :mask-closable="false"
    @update:show="(value: boolean) => $emit('update:show', value)"
  >
    <div class="category-manage">
      <n-select
        :value="selectedId ?? 0"
        :options="nodeOptions"
        :placeholder="t('4d048a9f362a47b9')"
        @update:value="selectNode"
      />
      <n-button size="small" secondary @click="startCreate">
        {{ t('7e3cdfaacb7a2ccf') }}
      </n-button>
      <n-input v-model:value="name" :placeholder="t('6a9c42e46d03fc9c')" />
      <n-select
        :value="parentValue"
        :options="parentOptions"
        :placeholder="t('f86f81cec24f6ccf')"
        @update:value="(value: number) => (parentValue = value)"
      />
      <n-input-number v-model:value="sort" :min="0" :placeholder="t('5c4ed4ddd4ac8bb6')" />
      <div class="category-manage__actions">
        <n-popconfirm
          v-if="selectedId !== null"
          :positive-text="t('2c3ce618b0eef584')"
          :negative-text="t('76882f60d46d99d1')"
          @positive-click="remove"
        >
          <template #trigger>
            <n-button size="small" type="error" ghost>
              {{ t('2c3ce618b0eef584') }}
            </n-button>
          </template>
          只允许删除没有子分类、没有资源的分类。
        </n-popconfirm>
        <span class="category-manage__spacer" />
        <n-button
          size="small"
          :disabled="!name.trim()"
          type="primary"
          :loading="busy"
          @click="save"
        >
          {{ selectedId === null ? t('825c4c611ebeddda') : t('9fe16103b2e338ac') }}
        </n-button>
      </div>
    </div>
  </n-modal>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, ref, watch } from 'vue'
import { NButton, NInput, NInputNumber, NModal, NPopconfirm, NSelect } from 'naive-ui'
import { notify } from '@/application/notify'
import { useCategoryTreeStore } from '@/application/stores/categoryTree'
import { useLibraryStore } from '@/application/stores/library'
import type { CategoryNode, ResourceType } from '@/domain'
const props = defineProps<{
  show: boolean
  type: ResourceType
  nodes: CategoryNode[]
  initialParentId?: number | null
}>()
const emit = defineEmits<{
  'update:show': [value: boolean]
}>()
const store = useCategoryTreeStore()
const library = useLibraryStore()
const selectedId = ref<number | null>(null)
const name = ref('')
const parentValue = ref(0)
const sort = ref(0)
const busy = ref(false)
watch(
  () => props.show,
  (show) => {
    if (!show) return
    if (props.initialParentId != null) {
      selectedId.value = null
      name.value = ''
      parentValue.value = props.initialParentId
      sort.value = 0
    } else {
      startCreate()
    }
  },
  {
    immediate: true,
  },
)
const flatOptions = computed(() => flattenWithPath(props.nodes))
const nodeOptions = computed(() => [
  {
    label: t('b73faedf239bfca6'),
    value: 0,
  },
  ...flatOptions.value.map((item) => ({
    label: item.path,
    value: item.node.id,
  })),
])
const parentOptions = computed(() => [
  {
    label: t('d94ddbe64dce41c7'),
    value: 0,
  },
  ...flatOptions.value
    .filter((item) => item.node.id !== selectedId.value)
    .map((item) => ({
      label: item.path,
      value: item.node.id,
    })),
])
function flattenWithPath(
  nodes: CategoryNode[],
  prefix = '',
): {
  node: CategoryNode
  path: string
}[] {
  const out: {
    node: CategoryNode
    path: string
  }[] = []
  for (const node of nodes) {
    const path = prefix ? `${prefix} / ${node.name}` : node.name
    out.push({
      node,
      path,
    })
    out.push(...flattenWithPath(node.children ?? [], path))
  }
  return out
}
function selectNode(value: number): void {
  if (value === 0) {
    startCreate()
    return
  }
  const node = flatOptions.value.find((item) => item.node.id === value)?.node
  if (!node) return
  selectedId.value = node.id
  name.value = node.name
  parentValue.value = node.parentId ?? 0
  sort.value = node.sort
}
function startCreate(): void {
  selectedId.value = null
  name.value = ''
  parentValue.value = 0
  sort.value = 0
}
async function save(): Promise<void> {
  if (!name.value.trim()) return
  busy.value = true
  try {
    if (selectedId.value === null) {
      await store.create(props.type, {
        name: name.value.trim(),
        parentId: parentValue.value || null,
        sort: sort.value,
      })
      notify.toast.success(t('28515b47eb480f22'))
    } else {
      await store.update(selectedId.value, props.type, {
        name: name.value.trim(),
        parentId: parentValue.value || null,
        sort: sort.value,
      })
      notify.toast.success(t('c6a1050f458a81cc'))
    }
  } catch (error) {
    notify.fromError(error, {
      context: t('32b7b9f598594261'),
    })
  } finally {
    busy.value = false
  }
}
async function remove(): Promise<void> {
  if (selectedId.value === null) return
  busy.value = true
  try {
    await store.remove(selectedId.value, props.type)
    library.invalidate({
      savedViews: true,
    })
    startCreate()
    notify.toast.success(t('492e50b6e68de9f7'))
  } catch (error) {
    notify.fromError(error, {
      context: t('977ed7b3565845cc'),
    })
  } finally {
    busy.value = false
  }
}
</script>

<style scoped lang="less">
.category-manage {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.category-manage__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.category-manage__spacer {
  flex: 1;
}
</style>
