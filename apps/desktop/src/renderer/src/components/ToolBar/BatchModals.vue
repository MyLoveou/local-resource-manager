<template>
  <n-modal
    v-model:show="collectionOpen"
    class="sm-dialog--sm"
    preset="card"
    :title="t('addToCollection' /* i18n: 加入合集 */)"
    :mask-closable="!collectionBusy"
    :close-on-esc="!collectionBusy"
  >
    <div class="batch-modals__form">
      <n-radio-group v-model:value="collectionMode" size="small" :disabled="collectionBusy">
        <n-radio-button value="add">
          {{ t('addToCollection' /* i18n: 加入合集 */) }}
        </n-radio-button>
        <n-radio-button value="remove">
          {{ t('removeFromCollection' /* i18n: 移出合集 */) }}
        </n-radio-button>
      </n-radio-group>
      <n-select
        v-model:value="collectionIds"
        multiple
        :options="collectionOptions"
        :placeholder="t('selectExistingCollections' /* i18n: 选择已有合集（可多选） */)"
        filterable
        :disabled="collectionBusy"
        @update:value="collectionTitle = ''"
      />
      <n-input
        v-if="collectionMode === 'add'"
        v-model:value="collectionTitle"
        :placeholder="t('orEnterANewCollectionName' /* i18n: 或输入新合集名称 */)"
        :disabled="collectionBusy"
        @keydown.enter.prevent="confirmCollection"
      />
      <p class="batch-modals__hint">
        {{
          collectionMode === 'add'
            ? t('batchAddCollectionsHint' /* i18n: 将把已选资源加入所选合集；资源仍保留在主库。 */)
            : t('batchRemoveCollectionsHint' /* i18n: 只从所选合集移除成员关系，不会删除资源。 */)
        }}
      </p>
    </div>
    <template #footer>
      <div class="batch-modals__actions">
        <n-button size="small" :disabled="collectionBusy" @click="collectionOpen = false">
          {{ t('cancel' /* i18n: 取消 */) }}
        </n-button>
        <n-button
          size="small"
          type="primary"
          :loading="collectionBusy"
          :disabled="
            collectionBusy ||
            (collectionIds.length === 0 && (!collectionTitle.trim() || collectionMode === 'remove'))
          "
          @click="confirmCollection"
        >
          {{ t('ok' /* i18n: 确定 */) }}
        </n-button>
      </div>
    </template>
  </n-modal>

  <n-modal
    v-model:show="categoryOpen"
    class="sm-dialog--sm"
    preset="card"
    :title="t('setCategory' /* i18n: 设置分类 */)"
    :mask-closable="!categoryBusy"
  >
    <div class="batch-modals__form">
      <n-select
        v-model:value="categoryIds"
        multiple
        filterable
        clearable
        :placeholder="t('selectCategoriesMultiple' /* i18n: 选择分类（可多选） */)"
        :options="categoryOptions"
        :disabled="categoryBusy"
      />
      <p class="batch-modals__hint">
        {{
          t(
            'appendKeepsExistingCategoriesRemoveOnly' /* i18n: 追加不会清空已有分类；移除只移除勾选的分类。 */,
          )
        }}
      </p>
    </div>
    <template #footer>
      <div class="batch-modals__actions">
        <n-button size="small" :disabled="categoryBusy" @click="categoryOpen = false">
          {{ t('cancel' /* i18n: 取消 */) }}
        </n-button>
        <n-button
          size="small"
          type="error"
          ghost
          :loading="categoryBusy"
          :disabled="categoryBusy || categoryIds.length === 0"
          @click="confirmCategories('remove')"
        >
          {{ t('remove2' /* i18n: 移除 */) }}
        </n-button>
        <n-button
          size="small"
          type="primary"
          :loading="categoryBusy"
          :disabled="categoryBusy || categoryIds.length === 0"
          @click="confirmCategories('add')"
        >
          {{ t('append' /* i18n: 追加 */) }}
        </n-button>
      </div>
    </template>
  </n-modal>

  <n-modal
    v-model:show="characterOpen"
    class="sm-dialog--sm"
    preset="card"
    :title="t('setCharacter' /* i18n: 设置角色 */)"
    :mask-closable="!characterBusy"
  >
    <n-select
      v-model:value="characterIds"
      multiple
      filterable
      clearable
      :placeholder="t('selectCharactersAnd' /* i18n: 选择角色（AND） */)"
      :options="characterOptions"
      :disabled="characterBusy"
    />
    <template #footer>
      <div class="batch-modals__actions">
        <n-button size="small" :disabled="characterBusy" @click="characterOpen = false">
          {{ t('cancel' /* i18n: 取消 */) }}
        </n-button>
        <n-button
          size="small"
          type="primary"
          :loading="characterBusy"
          :disabled="characterBusy || characterIds.length === 0"
          @click="confirmCharacters"
        >
          {{ t('addCharacters' /* i18n: 加入角色 */) }}
        </n-button>
      </div>
    </template>
  </n-modal>

  <n-modal
    v-model:show="personOpen"
    class="sm-dialog--sm"
    preset="card"
    :title="t('setCosplayer' /* i18n: 设置扮演者 */)"
    :mask-closable="!personBusy"
  >
    <n-select
      v-model:value="personIds"
      multiple
      filterable
      clearable
      :placeholder="t('selectCosplayersAnd' /* i18n: 选择扮演者（AND） */)"
      :options="personOptions"
      :disabled="personBusy"
    />
    <template #footer>
      <div class="batch-modals__actions">
        <n-button size="small" :disabled="personBusy" @click="personOpen = false">
          {{ t('cancel' /* i18n: 取消 */) }}
        </n-button>
        <n-button
          size="small"
          type="primary"
          :loading="personBusy"
          :disabled="personBusy || personIds.length === 0"
          @click="confirmPersons"
        >
          {{ t('addCosplayers' /* i18n: 加入扮演者 */) }}
        </n-button>
      </div>
    </template>
  </n-modal>
</template>

<script setup lang="ts">
/**
 * 顶栏批量整理的四个弹窗：合集、分类、角色、扮演者。
 *
 * 从 ToolBar 抽出：每个弹窗自带选项加载、提交与错误提示，
 * 父组件只负责开关和提交后的失效刷新。
 */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NModal, NRadioButton, NRadioGroup, NSelect } from 'naive-ui'
import { notify } from '@/application/notify'
import { useCategoryTreeStore } from '@/application/stores/categoryTree'
import { useLibraryStore } from '@/application/stores/library'
import { useShellBatchStore } from '@/application/stores/shellBatch'
import {
  flattenCategoryTree,
  type CategoryNode,
  type Collection,
  type ResourceType,
} from '@/domain'
import { getCategoryTree, listCharacters, listPersons } from '@/infrastructure/http'
import {
  addResourceIds,
  ensureCollection,
  listCollections,
  removeResourceIds,
} from '@/infrastructure/http/collections'

const collectionOpen = defineModel<boolean>('collectionsShow', { default: false })
const categoryOpen = defineModel<boolean>('categoriesShow', { default: false })
const characterOpen = defineModel<boolean>('charactersShow', { default: false })
const personOpen = defineModel<boolean>('personsShow', { default: false })

const props = defineProps<{
  ids: number[]
  categoryType: ResourceType
}>()

const emit = defineEmits<{ done: [] }>()

const { t } = useI18n()
const shellBatch = useShellBatchStore()
const library = useLibraryStore()
const categoryStore = useCategoryTreeStore()

const collectionBusy = ref(false)
const collections = ref<Collection[]>([])
const collectionIds = ref<number[]>([])
const collectionMode = ref<'add' | 'remove'>('add')
const collectionTitle = ref('')
const collectionOptions = computed(() =>
  collections.value.map((collection) => ({
    label: t('collectionWithCount' /* i18n: {title}（{count}） */, {
      title: collection.title,
      count: collection.memberCount,
    }),
    value: collection.id,
  })),
)

async function loadCollections(): Promise<void> {
  collectionIds.value = []
  collectionMode.value = 'add'
  collectionTitle.value = ''
  collectionBusy.value = false
  try {
    collections.value = await listCollections()
  } catch (error) {
    notify.fromError(error, { context: t('loadCollections' /* i18n: 读取合集 */) })
  }
}

async function confirmCollection(): Promise<void> {
  const ids = props.ids
  if (ids.length === 0) return
  const title = collectionTitle.value.trim()
  if (collectionIds.value.length === 0 && (!title || collectionMode.value === 'remove')) return
  collectionBusy.value = true
  try {
    const targetIds = [...collectionIds.value]
    if (collectionMode.value === 'add' && title) {
      targetIds.push(await ensureCollection({ title }))
    }
    if (collectionMode.value === 'remove') {
      let removed = 0
      for (const targetId of targetIds) removed += await removeResourceIds(targetId, ids)
      const summary = t(
        'removedName1ItemsFromName2Collections' /* i18n: 已从 {name2} 个合集移除 {name1} 项 */,
        { name1: removed, name2: targetIds.length },
      )
      shellBatch.setMessage(summary)
      notify.toast.success(summary)
    } else {
      let added = 0
      let skipped = 0
      let missing = 0
      for (const targetId of targetIds) {
        const result = await addResourceIds(targetId, ids)
        added += result.added
        skipped += result.skipped
        missing += result.missing
      }
      const extras = [
        skipped > 0
          ? t('skippedName1DuplicateItems' /* i18n: 跳过重复 {name1} 项 */, { name1: skipped })
          : '',
        missing > 0
          ? t('skippedName1MissingItems' /* i18n: 跳过缺失 {name1} 项 */, { name1: missing })
          : '',
      ].filter(Boolean)
      const summary = t(
        'addedName1ItemsToName2CollectionsName3' /* i18n: 已加入 {name1} 项到 {name2} 个合集{name3} */,
        {
          name1: added,
          name2: targetIds.length,
          name3: extras.length
            ? t('parenthesizedText' /* i18n: （{text}） */, { text: extras.join('，') })
            : '',
        },
      )
      shellBatch.setMessage(summary)
      notify.toast.success(summary)
    }
    collectionOpen.value = false
    emit('done')
  } catch (error) {
    notify.fromError(error, {
      context:
        collectionMode.value === 'add'
          ? t('addToCollection' /* i18n: 加入合集 */)
          : t('removeFromCollection' /* i18n: 移出合集 */),
    })
  } finally {
    collectionBusy.value = false
  }
}

const categoryBusy = ref(false)
const categoryIds = ref<number[]>([])
const categoryTree = ref<CategoryNode[]>([])
const categoryOptions = computed(() =>
  flattenCategoryTree(categoryTree.value).map((node) => ({ label: node.name, value: node.id })),
)

async function loadCategories(): Promise<void> {
  categoryIds.value = []
  categoryBusy.value = false
  try {
    categoryTree.value = await categoryStore.load(props.categoryType)
  } catch (error) {
    notify.fromError(error, { context: t('loadCategories' /* i18n: 读取分类 */) })
  }
}

async function confirmCategories(mode: 'add' | 'remove'): Promise<void> {
  if (categoryIds.value.length === 0) return
  categoryBusy.value = true
  try {
    const ok = await shellBatch.runBatch(
      mode === 'add' ? 'add_categories' : 'remove_categories',
      undefined,
      [...categoryIds.value],
    )
    if (!ok) {
      notify.toast.error(
        t(
          'categorizingName1DidNotFullySucceed' /* i18n: 分类{name1}未完全成功，请查看批量提示后重试 */,
          {
            name1: mode === 'add' ? t('append' /* i18n: 追加 */) : t('remove2' /* i18n: 移除 */),
          },
        ),
      )
      return
    }
    categoryOpen.value = false
    emit('done')
  } finally {
    categoryBusy.value = false
  }
}

const characterBusy = ref(false)
const characterIds = ref<number[]>([])
const characterOptions = ref<{ label: string; value: number }[]>([])

async function loadCharacters(): Promise<void> {
  characterIds.value = []
  characterBusy.value = false
  try {
    const characters = await listCharacters()
    characterOptions.value = characters.map((character) => ({
      label: character.workName ? `${character.name} · ${character.workName}` : character.name,
      value: character.id,
    }))
  } catch (error) {
    notify.fromError(error, { context: t('loadCharacter' /* i18n: 读取角色 */) })
  }
}

async function confirmCharacters(): Promise<void> {
  if (characterIds.value.length === 0) return
  characterBusy.value = true
  try {
    const ok = await shellBatch.runBatch('add_characters', undefined, undefined, [
      ...characterIds.value,
    ])
    if (!ok) {
      notify.toast.error(
        t('settingCharactersDidNotFullySucceed' /* i18n: 设置角色未完全成功，请查看批量提示 */),
      )
      return
    }
    characterOpen.value = false
    emit('done')
  } finally {
    characterBusy.value = false
  }
}

const personBusy = ref(false)
const personIds = ref<number[]>([])
const personOptions = ref<{ label: string; value: number }[]>([])

async function loadPersons(): Promise<void> {
  personIds.value = []
  personBusy.value = false
  try {
    personOptions.value = (await listPersons()).map((person) => ({
      label: person.name,
      value: person.id,
    }))
  } catch (error) {
    notify.fromError(error, { context: t('loadCosplayers' /* i18n: 读取扮演者 */) })
  }
}

async function confirmPersons(): Promise<void> {
  if (personIds.value.length === 0) return
  personBusy.value = true
  try {
    const ok = await shellBatch.runBatch('add_persons', undefined, undefined, undefined, [
      ...personIds.value,
    ])
    if (!ok) {
      notify.toast.error(
        t('settingCosplayersDidNotFullySucceed' /* i18n: 设置扮演者未完全成功，请查看批量提示 */),
      )
      return
    }
    personOpen.value = false
    emit('done')
  } finally {
    personBusy.value = false
  }
}

watch(collectionOpen, (open) => open && void loadCollections())
watch(categoryOpen, (open) => open && void loadCategories())
watch(characterOpen, (open) => open && void loadCharacters())
watch(personOpen, (open) => open && void loadPersons())
</script>

<style scoped lang="less">
.batch-modals__form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.batch-modals__hint {
  margin: 0;
  font-size: 12px;
  color: var(--sm-color-text-muted, #6b7280);
}

.batch-modals__actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
</style>
