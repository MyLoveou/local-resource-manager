<template>
  <n-modal
    v-model:show="collectionOpen"
    preset="card"
    :title="t('7ee3c7692a020eb1')"
    style="width: 380px"
    :mask-closable="!collectionBusy"
    :close-on-esc="!collectionBusy"
  >
    <div class="batch-modals__form">
      <n-select
        v-model:value="collectionId"
        :options="collectionOptions"
        :placeholder="t('9185af86ece9227e')"
        filterable
        :disabled="collectionBusy"
        @update:value="collectionTitle = ''"
      />
      <n-input
        v-model:value="collectionTitle"
        :placeholder="t('d896eaa71f023e39')"
        :disabled="collectionBusy"
        @update:value="collectionId = null"
        @keydown.enter.prevent="confirmCollection"
      />
      <p class="batch-modals__hint">
        {{ t('f38ffb230002c73e') }} {{ ids.length }} 项加入合集；资源仍保留在主库。
      </p>
    </div>
    <template #footer>
      <div class="batch-modals__actions">
        <n-button size="small" :disabled="collectionBusy" @click="collectionOpen = false">
          {{ t('76882f60d46d99d1') }}
        </n-button>
        <n-button
          size="small"
          type="primary"
          :loading="collectionBusy"
          :disabled="collectionBusy || (!collectionId && !collectionTitle.trim())"
          @click="confirmCollection"
        >
          {{ t('9ca9cba35a0b0472') }}
        </n-button>
      </div>
    </template>
  </n-modal>

  <n-modal
    v-model:show="categoryOpen"
    preset="card"
    :title="t('56076742f3ac0e90')"
    style="width: 400px"
    :mask-closable="!categoryBusy"
  >
    <div class="batch-modals__form">
      <n-select
        v-model:value="categoryIds"
        multiple
        filterable
        clearable
        :placeholder="t('abdca467032cd826')"
        :options="categoryOptions"
        :disabled="categoryBusy"
      />
      <p class="batch-modals__hint">{{ t('2c00cbb4005956b1') }}</p>
    </div>
    <template #footer>
      <div class="batch-modals__actions">
        <n-button size="small" :disabled="categoryBusy" @click="categoryOpen = false">
          {{ t('76882f60d46d99d1') }}
        </n-button>
        <n-button
          size="small"
          type="error"
          ghost
          :loading="categoryBusy"
          :disabled="categoryBusy || categoryIds.length === 0"
          @click="confirmCategories('remove')"
        >
          {{ t('bc63c1415984c172') }}
        </n-button>
        <n-button
          size="small"
          type="primary"
          :loading="categoryBusy"
          :disabled="categoryBusy || categoryIds.length === 0"
          @click="confirmCategories('add')"
        >
          {{ t('afca16bbb0db49c0') }}
        </n-button>
      </div>
    </template>
  </n-modal>

  <n-modal
    v-model:show="characterOpen"
    preset="card"
    :title="t('a0337c8ac2a8b190')"
    style="width: 420px"
    :mask-closable="!characterBusy"
  >
    <n-select
      v-model:value="characterIds"
      multiple
      filterable
      clearable
      :placeholder="t('31afeebc7334564b')"
      :options="characterOptions"
      :disabled="characterBusy"
    />
    <template #footer>
      <div class="batch-modals__actions">
        <n-button size="small" :disabled="characterBusy" @click="characterOpen = false">
          {{ t('76882f60d46d99d1') }}
        </n-button>
        <n-button
          size="small"
          type="primary"
          :loading="characterBusy"
          :disabled="characterBusy || characterIds.length === 0"
          @click="confirmCharacters"
        >
          {{ t('b73c3f4fb9025e8d') }}
        </n-button>
      </div>
    </template>
  </n-modal>

  <n-modal
    v-model:show="personOpen"
    preset="card"
    :title="t('bdb36fdea45944ef')"
    style="width: 420px"
    :mask-closable="!personBusy"
  >
    <n-select
      v-model:value="personIds"
      multiple
      filterable
      clearable
      :placeholder="t('2a425aaae981d256')"
      :options="personOptions"
      :disabled="personBusy"
    />
    <template #footer>
      <div class="batch-modals__actions">
        <n-button size="small" :disabled="personBusy" @click="personOpen = false">
          {{ t('76882f60d46d99d1') }}
        </n-button>
        <n-button
          size="small"
          type="primary"
          :loading="personBusy"
          :disabled="personBusy || personIds.length === 0"
          @click="confirmPersons"
        >
          {{ t('583ec0d0d631dbea') }}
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
import { NButton, NInput, NModal, NSelect } from 'naive-ui'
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
  addCollectionItems,
  createCollection,
  listCollections,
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
const collectionId = ref<number | null>(null)
const collectionTitle = ref('')
const collectionOptions = computed(() =>
  collections.value.map((collection) => ({
    label: `${collection.title}（${collection.memberCount}）`,
    value: collection.id,
  })),
)

async function loadCollections(): Promise<void> {
  collectionId.value = null
  collectionTitle.value = ''
  collectionBusy.value = false
  try {
    collections.value = await listCollections()
  } catch (error) {
    notify.fromError(error, { context: t('c69c6532120ceb40') })
  }
}

async function confirmCollection(): Promise<void> {
  const ids = props.ids
  if (ids.length === 0) return
  const title = collectionTitle.value.trim()
  if (!title && collectionId.value == null) return
  collectionBusy.value = true
  try {
    let targetId = collectionId.value
    let targetTitle =
      collections.value.find((collection) => collection.id === targetId)?.title ?? ''
    if (title) {
      const created = await createCollection({ title })
      targetId = created.id ?? null
      targetTitle = created.title
    }
    if (targetId == null) return
    let added = 0
    let skipped = 0
    let missing = 0
    for (let index = 0; index < ids.length; index += 200) {
      const result = await addCollectionItems(targetId, ids.slice(index, index + 200))
      added += result.added
      skipped += result.skipped
      missing += result.missing
    }
    const extras = [
      skipped > 0 ? t('60a6b5717d161faa', { name1: skipped }) : '',
      missing > 0 ? t('538ef8288a68c79b', { name1: missing }) : '',
    ].filter(Boolean)
    const summary = t('98bf8e9ed5dce8db', {
      name1: added,
      name2: targetTitle || t('83fa08fa680ad053'),
      name3: extras.length ? `（${extras.join('，')}）` : '',
    })
    shellBatch.message = summary
    notify.toast.success(summary)
    collectionOpen.value = false
    emit('done')
  } catch (error) {
    notify.fromError(error, { context: t('7ee3c7692a020eb1') })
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
    notify.fromError(error, { context: t('3cc18dac92072916') })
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
        t('ab25265cad03e808', {
          name1: mode === 'add' ? t('afca16bbb0db49c0') : t('bc63c1415984c172'),
        }),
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
    notify.fromError(error, { context: t('1c10a45dc8868677') })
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
      notify.toast.error(t('daa221784c447e7f'))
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
    notify.fromError(error, { context: t('f63f63c91eb110d7') })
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
      notify.toast.error(t('fa00b3451f870026'))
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
