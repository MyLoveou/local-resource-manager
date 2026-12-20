<template>
  <div class="browse-controls">
    <n-input
      size="small"
      clearable
      :placeholder="placeholder"
      :value="draftQ"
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
      {{
        session.order === 'desc'
          ? t('descending' /* i18n: 降序 */)
          : t('ascending' /* i18n: 升序 */)
      }}
    </n-button>
    <n-button-group size="small" class="browse-controls__layout">
      <n-button
        size="small"
        :type="viewOptions.layout === 'visual' ? 'primary' : 'default'"
        :aria-pressed="viewOptions.layout === 'visual'"
        @click="viewOptions.setLayout('visual')"
      >
        {{ t('grid' /* i18n: 网格 */) }}
      </n-button>
      <n-button
        size="small"
        :type="viewOptions.layout === 'compact' ? 'primary' : 'default'"
        :aria-pressed="viewOptions.layout === 'compact'"
        @click="viewOptions.setLayout('compact')"
      >
        {{ t('compactList' /* i18n: 紧凑列表 */) }}
      </n-button>
    </n-button-group>
    <n-select
      size="small"
      class="browse-controls__tags"
      multiple
      filterable
      clearable
      :placeholder="t('tags' /* i18n: 标签 */)"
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
      :placeholder="t('characters' /* i18n: 角色 */)"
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
      :placeholder="t('actors' /* i18n: 扮演者 */)"
      :options="personOptions"
      :value="session.personIds"
      @update:value="(value: number[]) => patch({ personIds: value ?? [] })"
    />
    <MediaFiltersPopover
      v-if="showMediaFilters"
      :media="session.media"
      @update:media="(value: MediaFilter) => patch({ media: value })"
    />
    <n-checkbox
      v-if="props.status !== 'trashed' && !session.q"
      size="small"
      :checked="viewOptions.includeCollected"
      @update:checked="(checked: boolean) => viewOptions.setIncludeCollected(checked)"
    >
      {{ t('showResourcesInCollection' /* i18n: 显示合集内资源 */) }}
    </n-checkbox>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { NButton, NButtonGroup, NCheckbox, NInput, NSelect } from 'naive-ui'
import {
  SORT_LABELS,
  allowedSortKeys,
  type MediaFilter,
  type ResourceStatus,
  type ResourceType,
} from '@/domain'
import { useBrowseQueryStore } from '@/application/stores/browseQuery'
import { useViewOptionsStore } from '@/application/stores/viewOptions'
import { useEntityOptions } from '@/hooks/useEntityOptions'
import MediaFiltersPopover from '@/components/MediaFiltersPopover/index.vue'

const props = defineProps<{
  type?: ResourceType
  status?: ResourceStatus
  placeholder: string
}>()

const browse = useBrowseQueryStore()
const viewOptions = useViewOptionsStore()
const session = computed(() => browse.ensure(props.type, props.status))
// 仅作为输入防抖草稿，真源是 session.q；无类型的浏览页与顶栏共用全局 store.q
const draftQ = ref(session.value.q)
const isGlobalSearch = computed(() => props.type === undefined && props.status !== 'trashed')
const showMediaFilters = computed(() => props.type === 'video')
const entityOptions = useEntityOptions(() => props.type)
const { tagOptions, characterOptions, personOptions } = entityOptions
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
    draftQ.value = value
  },
)

onMounted(() => void entityOptions.reload())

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
  media?: MediaFilter
}): void {
  browse.patch(props.type, props.status, partial)
}

function commitQ(): void {
  if (isGlobalSearch.value) browse.setQuery(draftQ.value)
  else patch({ q: draftQ.value })
}

function onQ(value: string): void {
  draftQ.value = value
  if (timer) clearTimeout(timer)
  timer = setTimeout(commitQ, 300)
}

function flushQ(): void {
  if (timer) clearTimeout(timer)
  commitQ()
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
  min-height: 44px;
  padding: 6px 0;
  flex-shrink: 0;
}

.browse-controls :deep(.n-input) {
  flex: 1 1 320px;
  min-width: 180px;
  max-width: 420px;
}

.browse-controls__sort {
  width: 132px;
}

.browse-controls__layout {
  flex: 0 0 auto;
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
