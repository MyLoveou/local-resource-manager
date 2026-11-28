<template>
  <div class="browse-controls">
    <n-input
      size="small"
      clearable
      :placeholder="placeholder"
      :value="localQ"
      @update:value="onQ"
      @keydown.enter.prevent="flushQ"
    />
    <n-select
      size="small"
      class="browse-controls__sort"
      :options="sortOptions"
      :value="session.sort"
      @update:value="(value: string) => patch({ sort: value })"
    />
    <n-button size="small" @click="toggleOrder">
      {{ session.order === 'desc' ? t('7141ff9cbed4d42f') : t('2f64bf2e81e2bf21') }}
    </n-button>
    <n-select
      size="small"
      class="browse-controls__tags"
      multiple
      filterable
      clearable
      :placeholder="t('48626949531bd197')"
      :options="tagOptions"
      :value="session.tagIds"
      @update:value="(value: number[]) => patch({ tagIds: value ?? [] })"
    />
    <n-select
      size="small"
      class="browse-controls__characters"
      multiple
      filterable
      clearable
      :placeholder="t('f20d0caa37bfee65')"
      :options="characterOptions"
      :value="session.characterIds"
      @update:value="(value: number[]) => patch({ characterIds: value ?? [] })"
    />
    <n-select
      size="small"
      class="browse-controls__characters"
      multiple
      filterable
      clearable
      :placeholder="t('3d32d1a3e6899e5a')"
      :options="personOptions"
      :value="session.personIds"
      @update:value="(value: number[]) => patch({ personIds: value ?? [] })"
    />
    <n-checkbox
      v-if="props.status !== 'trashed' && !session.q"
      size="small"
      :checked="viewOptions.includeCollected"
      @update:checked="(checked: boolean) => viewOptions.setIncludeCollected(checked)"
    >
      {{ t('3a9889d663593c08') }}
    </n-checkbox>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { NButton, NCheckbox, NInput, NSelect } from 'naive-ui'
import { getTags, listCharacters, listPersons } from '@/infrastructure/http'
import { SORT_LABELS, allowedSortKeys, type ResourceStatus, type ResourceType } from '@/domain'
import { useBrowseQueryStore } from '@/application/stores/browseQuery'
import { useViewOptionsStore } from '@/application/stores/viewOptions'
import { useLibraryStore } from '@/application/stores/library'

const props = defineProps<{
  type?: ResourceType
  status?: ResourceStatus
  placeholder: string
}>()

const browse = useBrowseQueryStore()
const viewOptions = useViewOptionsStore()
const library = useLibraryStore()
const session = computed(() => browse.ensure(props.type, props.status))
const localQ = ref(session.value.q)
const tagOptions = ref<{ label: string; value: number }[]>([])
const characterOptions = ref<{ label: string; value: number }[]>([])
const personOptions = ref<{ label: string; value: number }[]>([])
let timer: ReturnType<typeof setTimeout> | undefined

const sortOptions = computed(() =>
  allowedSortKeys(props.status === 'trashed' ? undefined : props.type).map((key) => ({
    label: SORT_LABELS[key] ?? key,
    value: key,
  })),
)

watch(
  () => session.value.q,
  (value) => {
    localQ.value = value
  },
)

onMounted(() => {
  void loadTags()
  void loadCharacters()
  void loadPersons()
})

watch(
  () => props.type,
  () => {
    void loadTags()
  },
)

watch(
  () => library.tagsRevision,
  () => {
    void loadTags()
  },
)

async function loadCharacters(): Promise<void> {
  try {
    const characters = await listCharacters()
    characterOptions.value = characters.map((character) => ({
      label: character.workName ? `${character.name} · ${character.workName}` : character.name,
      value: character.id,
    }))
  } catch {
    characterOptions.value = []
  }
}

async function loadPersons(): Promise<void> {
  try {
    const persons = await listPersons()
    personOptions.value = persons.map((person) => ({ label: person.name, value: person.id }))
  } catch {
    personOptions.value = []
  }
}

async function loadTags(): Promise<void> {
  // 本类标签：给类型时只拉该类型实际打过的标签；全库页不传类型（全部标签）
  const tags = await getTags(props.type)
  tagOptions.value = tags.flatMap((tag) =>
    tag.id === undefined ? [] : [{ label: tag.name, value: tag.id }],
  )
}

onUnmounted(() => {
  if (timer) clearTimeout(timer)
})

function patch(partial: {
  q?: string
  sort?: string
  order?: 'asc' | 'desc'
  tagIds?: number[]
  characterIds?: number[]
  personIds?: number[]
  categoryIds?: number[]
  uncategorized?: boolean
  includeCollected?: boolean
}): void {
  browse.patch(props.type, props.status, partial)
}

function onQ(value: string): void {
  localQ.value = value
  if (timer) clearTimeout(timer)
  timer = setTimeout(() => {
    patch({ q: localQ.value })
  }, 300)
}

function flushQ(): void {
  if (timer) clearTimeout(timer)
  patch({ q: localQ.value })
}

function toggleOrder(): void {
  patch({ order: session.value.order === 'desc' ? 'asc' : 'desc' })
}
</script>

<style scoped lang="less">
.browse-controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sm-space-2);
  padding: var(--sm-space-2);
  flex-shrink: 0;
}

.browse-controls__sort {
  width: 140px;
}

.browse-controls__tags {
  min-width: 160px;
  flex: 1;
}

.browse-controls__characters {
  min-width: 150px;
  flex: 1;
}
</style>
