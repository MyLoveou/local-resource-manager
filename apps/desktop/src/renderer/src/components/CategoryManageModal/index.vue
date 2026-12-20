<template>
  <n-modal
    class="sm-dialog--sm"
    :show="show"
    preset="card"
    :title="t('manageCategories' /* i18n: 管理分类 */)"
    :header-style="{ fontSize: 'var(--sm-font-md)' }"
    :content-style="{ fontSize: 'var(--sm-font-base)' }"
    :mask-closable="false"
    @update:show="(value: boolean) => $emit('update:show', value)"
  >
    <div class="category-manage">
      <div class="sm-form-row">
        <span class="sm-form-row__label">{{ t('category' /* i18n: 分类 */) }}</span>
        <div class="category-manage__picker">
          <n-select
            :value="selectedId ?? 0"
            :options="nodeOptions"
            :placeholder="t('selectACategoryToEditOr' /* i18n: 选择要编辑的分类，或新建 */)"
            @update:value="selectNode"
          />
          <n-button size="small" secondary @click="startCreate">
            {{ t('newRootCategory' /* i18n: 新建根分类 */) }}
          </n-button>
        </div>
      </div>
      <div class="sm-form-row">
        <span class="sm-form-row__label">{{ t('categoryName' /* i18n: 分类名称 */) }}</span>
        <n-input v-model:value="name" :placeholder="t('categoryName' /* i18n: 分类名称 */)" />
      </div>
      <div class="sm-form-row">
        <span class="sm-form-row__label">{{ t('parentCategory' /* i18n: 父分类 */) }}</span>
        <n-select
          :value="parentValue"
          :options="parentOptions"
          :placeholder="t('parentCategory' /* i18n: 父分类 */)"
          @update:value="(value: number) => (parentValue = value)"
        />
      </div>
      <div class="sm-form-row">
        <span class="sm-form-row__label">{{ t('order' /* i18n: 排序 */) }}</span>
        <n-input-number v-model:value="sort" :min="0" :placeholder="t('order' /* i18n: 排序 */)" />
      </div>
      <div v-if="privacyConfigured" class="sm-form-row">
        <span class="sm-form-row__label">{{ t('privateCategory' /* i18n: 隐私分类 */) }}</span>
        <div class="category-manage__private">
          <n-switch v-model:value="isPrivate" />
          <span class="sm-hint">{{
            t('privateCategoryHint' /* i18n: 锁定隐私库后，该分类及其整棵子树会从库中隐藏。 */)
          }}</span>
        </div>
      </div>
      <div class="sm-actions category-manage__actions">
        <n-popconfirm
          v-if="selectedId !== null"
          :positive-text="t('delete' /* i18n: 删除 */)"
          :negative-text="t('cancel' /* i18n: 取消 */)"
          @positive-click="remove"
        >
          <template #trigger>
            <n-button size="small" type="error" ghost>
              {{ t('delete' /* i18n: 删除 */) }}
            </n-button>
          </template>
          {{
            t(
              'hardcodedBOnlyDeleteEmptyCategory' /* i18n: 只允许删除没有子分类、没有资源的分类。 */,
            )
          }}
        </n-popconfirm>
        <span class="category-manage__spacer" />
        <n-button
          size="small"
          :disabled="!name.trim()"
          type="primary"
          :loading="busy"
          @click="save"
        >
          {{ selectedId === null ? t('create' /* i18n: 创建 */) : t('save' /* i18n: 保存 */) }}
        </n-button>
      </div>
    </div>
  </n-modal>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, ref, watch } from 'vue'
import { NButton, NInput, NInputNumber, NModal, NPopconfirm, NSelect, NSwitch } from 'naive-ui'
import { notify } from '@/application/notify'
import { useCategoryTreeStore } from '@/application/stores/categoryTree'
import { useLibraryStore } from '@/application/stores/library'
import { usePrivacyStatus } from '@/hooks/usePrivacyStatus'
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
const { configured: privacyConfigured } = usePrivacyStatus()
const selectedId = ref<number | null>(null)
const name = ref('')
const parentValue = ref(0)
const sort = ref(0)
const isPrivate = ref(false)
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
      isPrivate.value = false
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
    label: t('newCategory' /* i18n: 新建分类 */),
    value: 0,
  },
  ...flatOptions.value.map((item) => ({
    label: item.path,
    value: item.node.id,
  })),
])
const parentOptions = computed(() => [
  {
    label: t('rootCategory' /* i18n: 根分类 */),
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
  isPrivate.value = Boolean(node.private)
}
function startCreate(): void {
  selectedId.value = null
  name.value = ''
  parentValue.value = 0
  sort.value = 0
  isPrivate.value = false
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
        private: isPrivate.value,
      })
      notify.toast.success(t('categoryCreated' /* i18n: 分类已创建 */))
    } else {
      await store.update(selectedId.value, props.type, {
        name: name.value.trim(),
        parentId: parentValue.value || null,
        sort: sort.value,
        private: isPrivate.value,
      })
      notify.toast.success(t('categorySaved' /* i18n: 分类已保存 */))
    }
  } catch (error) {
    notify.fromError(error, {
      context: t('saveCategory' /* i18n: 保存分类 */),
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
    notify.toast.success(t('categoryDeleted' /* i18n: 分类已删除 */))
  } catch (error) {
    notify.fromError(error, {
      context: t('deleteCategory' /* i18n: 删除分类 */),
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
  gap: var(--sm-space-3);
}

.category-manage__picker {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
}

.category-manage__picker > :first-child {
  flex: 1;
  min-width: 0;
}

.category-manage__actions {
  align-items: center;
  margin-top: var(--sm-space-2);
}

.category-manage__spacer {
  flex: 1;
}

.category-manage__private {
  display: flex;
  align-items: center;
  gap: var(--sm-space-3);
  min-width: 0;
}
</style>
