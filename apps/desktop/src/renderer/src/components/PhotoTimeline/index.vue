<template>
  <div class="photo-timeline">
    <div v-if="!hideFilters" class="photo-timeline__filters">
      <n-select
        size="small"
        clearable
        :placeholder="t('year' /* i18n: 年份 */)"
        :options="yearOptions"
        :value="year"
        class="photo-timeline__year"
        @update:value="(value: number | null) => (year = value ?? null)"
      />
      <n-select
        size="small"
        clearable
        :placeholder="t('month' /* i18n: 月份 */)"
        :options="monthOptions"
        :value="month"
        class="photo-timeline__month-filter"
        @update:value="(value: number | null) => (month = value ?? null)"
      />
      <n-select
        size="small"
        multiple
        clearable
        filterable
        :placeholder="t('tagsAnd' /* i18n: 标签（AND） */)"
        :options="tagOptions"
        :value="tagIds"
        class="photo-timeline__tags"
        @update:value="(value: number[]) => (tagIds = value ?? [])"
      />
      <n-select
        size="small"
        multiple
        clearable
        filterable
        :placeholder="t('characters' /* i18n: 角色 */)"
        :options="characterOptions"
        :value="characterIds"
        class="photo-timeline__characters"
        @update:value="(value: number[]) => (characterIds = value ?? [])"
      />
      <n-select
        size="small"
        multiple
        clearable
        filterable
        :placeholder="t('actors' /* i18n: 扮演者 */)"
        :options="personOptions"
        :value="personIds"
        class="photo-timeline__characters"
        @update:value="(value: number[]) => (personIds = value ?? [])"
      />
      <n-checkbox
        size="small"
        :checked="includeAll"
        @update:checked="(checked: boolean) => (includeAll = checked)"
      >
        {{ t('showAllPhotos' /* i18n: 显示全部照片 */) }}
      </n-checkbox>
      <n-checkbox
        size="small"
        :checked="includeUntimed"
        @update:checked="(checked: boolean) => (includeUntimed = checked)"
      >
        {{ t('includeUnknownDates' /* i18n: 包含未知时间 */) }}
      </n-checkbox>
      <n-button v-if="!embedded" size="small" :loading="backfilling" @click="runBackfill">
        {{ t('backfillCaptureTime' /* i18n: 回填拍摄时间 */) }}
      </n-button>
      <PhotoBurstsTrigger @open="openPhoto" />
    </div>

    <div v-if="layout === 'stream' && timeline && months.length" class="photo-timeline__density">
      <button
        v-for="group in months"
        :key="group.key"
        type="button"
        class="photo-timeline__density-item"
        :style="{
          flexGrow: Math.max(
            1,
            group.days.reduce((sum, day) => sum + day.count, 0),
          ),
        }"
        @click="scrollToMonth(group.key)"
      >
        <span>{{ group.label }}</span>
      </button>
    </div>

    <JustifiedMediaGrid
      v-if="layout === 'grid' && !loading && timeline && timeline.total > 0"
      class="photo-timeline__grid"
      :tiles="gridTiles"
      :selected-ids="selectedId !== null ? [selectedId] : []"
      :has-more="hasMore"
      :loading-more="loadingMore"
      :total="timeline.total"
      interactive="viewer"
      @select="selectPhoto"
      @open="openPhoto"
      @near-end="loadMore"
      @load-more="loadMore"
    />
    <div v-else ref="scrollRef" class="photo-timeline__scroll" @scroll="onStreamScroll">
      <div v-if="loading" class="photo-timeline__skeleton">
        <span v-for="index in 3" :key="index" class="photo-timeline__skeleton-row" />
      </div>
      <EmptyGuide
        v-else-if="!timeline || timeline.total === 0"
        :hint="
          t('noPhotosToShowYetAfter' /* i18n: 还没有可显示的照片。导入后可按拍摄时间在这里浏览。 */)
        "
      />
      <template v-else>
        <div class="photo-timeline__virtual-spacer" :style="{ height: `${totalSize}px` }">
          <div
            v-for="vItem in virtualItems"
            :key="virtualDays[vItem.index].key"
            :ref="measureDay"
            :data-index="vItem.index"
            class="photo-timeline__virtual-item"
            :style="{ transform: `translateY(${vItem.start}px)` }"
          >
            <template v-if="virtualDays[vItem.index]">
              <h3 v-if="virtualDays[vItem.index].monthLabel" class="photo-timeline__month">
                {{ virtualDays[vItem.index].monthLabel }}
              </h3>
              <div class="photo-timeline__day-section">
                <div class="photo-timeline__day-head">
                  <span class="photo-timeline__day-label">
                    {{ formatDayTitle(virtualDays[vItem.index]) }}
                  </span>
                  <div class="photo-timeline__day-actions">
                    <n-button
                      v-if="!virtualDays[vItem.index].unknown"
                      text
                      size="tiny"
                      @click="editDateNote(virtualDays[vItem.index].date)"
                    >
                      {{
                        dateNotes[virtualDays[vItem.index].date]
                          ? t('editNote' /* i18n: 编辑备注 */)
                          : t('addNote' /* i18n: 添加备注 */)
                      }}
                    </n-button>
                    <n-button
                      v-if="!hideFilters"
                      text
                      size="tiny"
                      @click="
                        openDay(
                          virtualDays[vItem.index].unknown ? null : virtualDays[vItem.index].date,
                        )
                      "
                    >
                      {{ t('viewDay' /* i18n: 查看当天 */) }}
                    </n-button>
                  </div>
                </div>
                <div
                  v-if="
                    !virtualDays[vItem.index].unknown && dateNotes[virtualDays[vItem.index].date]
                  "
                  class="photo-timeline__note"
                >
                  <strong v-if="dateNotes[virtualDays[vItem.index].date].title">
                    {{ dateNotes[virtualDays[vItem.index].date].title }}
                  </strong>
                  <span
                    v-if="dateNotes[virtualDays[vItem.index].date].locationName"
                    class="photo-timeline__note-location"
                  >
                    {{ dateNotes[virtualDays[vItem.index].date].locationName }}
                  </span>
                  <p v-if="dateNotes[virtualDays[vItem.index].date].body">
                    {{ dateNotes[virtualDays[vItem.index].date].body }}
                  </p>
                </div>
                <div class="photo-timeline__row-wrap">
                  <PhotoRow
                    :photos="virtualDays[vItem.index].day.photos"
                    :layout="
                      virtualDays[vItem.index].unknown
                        ? unknownLayout
                        : layoutForDay(virtualDays[vItem.index].date)
                    "
                    :selected-ids="selectedId !== null ? [selectedId] : []"
                    @select="selectPhoto"
                    @open="openPhoto"
                  />
                </div>
              </div>
            </template>
          </div>
        </div>
        <p class="photo-timeline__total">
          {{ t('total' /* i18n: 共 */) }}
          {{ t('hardcodedCImageCount' /* i18n: {count} 张 */, { count: timeline.total }) }}
        </p>
        <div v-if="hasMore || loadingMore" class="photo-timeline__more">
          <span v-if="loadingMore">{{ t('loading' /* i18n: 加载中… */) }}</span>
          <n-button v-else size="small" @click="loadMore">
            {{ t('loadMore' /* i18n: 加载更多 */) }}
          </n-button>
        </div>
      </template>
    </div>
    <TimelineNoteModal
      v-model:show="noteOpen"
      :date="noteDate"
      :note="noteDraft"
      @saved="onDateNoteSaved"
      @deleted="onDateNoteDeleted"
    />
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { NButton, NCheckbox, NSelect } from 'naive-ui'
import { useElementSize } from '@vueuse/core'
import EmptyGuide from '@/components/EmptyGuide/index.vue'
import JustifiedMediaGrid from '@/components/JustifiedMediaGrid/index.vue'
import TimelineNoteModal from '@/components/TimelineNoteModal/index.vue'
import PhotoBurstsTrigger from '@/components/PhotoBurstsTrigger/index.vue'
import PhotoRow from './PhotoRow.vue'
import { notify } from '@/application/notify'
import { useSelectionStore } from '@/application/stores/selection'
import { useLibraryStore } from '@/application/stores/library'
import { openResource } from '@/infrastructure/consume/consumeResource'
import { backfillPhotos, getPhotoTimeline } from '@/infrastructure/http'
import type {
  CategoryRule,
  PhotoTimeline as PhotoTimelineData,
  ResourceType,
  SavedViewFilters,
  TimelineScope,
} from '@/domain'
import { photoViewScopeFor } from '@/domain/capabilities'
import { photoDayMessage } from '@/domain/photo'
import { useTimelineVirtual, type VirtualDay } from '@/hooks/useTimelineVirtual'
import { useTimelineNotes } from '@/hooks/useTimelineNotes'
import { useTimelineOptions } from '@/hooks/useTimelineOptions'
import { useTimelineFilters } from '@/hooks/useTimelineFilters'
import { PAGE_SIZE, useTimelinePaging } from '@/hooks/useTimelinePaging'

const props = withDefaults(
  defineProps<{
    type?: ResourceType
    categoryIds?: number[]
    tagIds?: number[]
    characterIds?: number[]
    personIds?: number[]
    scope?: TimelineScope
    rules?: SavedViewFilters
    hideFilters?: boolean
    embedded?: boolean
    layout?: 'stream' | 'grid'
  }>(),
  {
    type: 'image',
    categoryIds: () => [],
    tagIds: () => [],
    characterIds: () => [],
    personIds: () => [],
    scope: undefined,
    rules: () => ({
      image: { include: [], exclude: [] },
      video: { include: [], exclude: [] },
      tagIds: [],
      characterIds: [],
      personIds: [],
      includeUntimed: false,
    }),
    hideFilters: false,
    embedded: false,
    layout: 'stream',
  },
)

const emit = defineEmits<{
  openDay: [
    payload: {
      date: string | null
      includeAll: boolean
      categoryIds: number[]
      tagIds: number[]
    },
  ]
}>()

const route = useRoute()
const selection = useSelectionStore()
const library = useLibraryStore()

const timeline = ref<PhotoTimelineData | null>(null)
const loading = ref(false)
let loadGeneration = 0
const effectiveScope = computed(() => props.scope ?? photoViewScopeFor(props.type) ?? 'image')
const backfilling = ref(false)
const { includeAll, includeUntimed, year, month, tagIds, characterIds, personIds, readQuery } =
  useTimelineFilters(props)
const scrollRef = ref<HTMLElement | null>(null)
const { width: scrollWidth } = useElementSize(scrollRef)
const layoutWidth = computed(() => Math.max(1, scrollWidth.value - 32))

const currentYear = new Date().getFullYear()
const yearOptions = Array.from({ length: 10 }, (_, index) => {
  const value = currentYear - index
  return { label: String(value), value }
})
const monthOptions = Array.from({ length: 12 }, (_, index) => {
  const value = index + 1
  return { label: t('monthName1' /* i18n: {name1} 月 */, { name1: value }), value }
})

const {
  dateNotes,
  noteOpen,
  noteDate,
  noteDraft,
  editDateNote,
  onDateNoteSaved,
  onDateNoteDeleted,
  loadDateNotes,
} = useTimelineNotes(timeline)

const { tagOptions, characterOptions, personOptions, loadTagOptions, loadPersons, loadCharacters } =
  useTimelineOptions(() => props.type)

const {
  layoutForDay,
  unknownLayout,
  months,
  virtualDays,
  virtualItems,
  totalSize,
  measureDay,
  scrollToMonth,
  dayLabel,
} = useTimelineVirtual({ timeline, dateNotes, scrollRef, layoutWidth })

const selectedId = computed(() => selection.selectedId)
function allTiles() {
  const pending = timeline.value
  if (!pending) return []
  return [...pending.days.flatMap((day) => day.photos), ...pending.unknownPhotos]
}

const gridTiles = computed(() => allTiles())
const imageViewerIds = computed(() =>
  allTiles()
    .filter((photo) => photo.kind !== 'video')
    .map((photo) => photo.id),
)
const videoPlayerIds = computed(() =>
  allTiles()
    .filter((photo) => photo.kind === 'video')
    .map((photo) => photo.id),
)

function selectPhoto(id: number): void {
  selection.select(id)
}
function openPhoto(id: number): void {
  const tile = allTiles().find((photo) => photo.id === id)
  if (!tile) return
  void openResource(
    { id: tile.id, type: tile.kind },
    { playlist: tile.kind === 'video' ? videoPlayerIds.value : imageViewerIds.value },
  )
}

function formatDayTitle(day: VirtualDay): string {
  const { key, values } = photoDayMessage(day.unknown ? null : dayLabel(day.date), day.day.count)
  return t(key, values)
}

function timelineQuery(): Parameters<typeof getPhotoTimeline>[0] {
  const imageRule: CategoryRule = props.scope
    ? props.rules.image
    : { include: props.categoryIds, exclude: [] }
  const videoRule: CategoryRule = props.scope ? props.rules.video : { include: [], exclude: [] }
  return {
    scope: effectiveScope.value,
    characterIds: props.characterIds.length
      ? props.characterIds
      : props.hideFilters
        ? props.rules.characterIds.length
          ? props.rules.characterIds
          : undefined
        : characterIds.value.length
          ? characterIds.value
          : undefined,
    personIds: props.personIds.length
      ? props.personIds
      : props.hideFilters
        ? props.rules.personIds?.length
          ? props.rules.personIds
          : undefined
        : personIds.value.length
          ? personIds.value
          : undefined,
    includeAll: includeAll.value,
    year: year.value ?? undefined,
    month: month.value ?? undefined,
    imageRule,
    videoRule,
    tagIds: props.hideFilters
      ? props.rules.tagIds.length
        ? props.rules.tagIds
        : undefined
      : tagIds.value.length
        ? tagIds.value
        : undefined,
    dateFrom: props.hideFilters ? props.rules.dateFrom : null,
    dateTo: props.hideFilters ? props.rules.dateTo : null,
    includeUntimed: props.hideFilters ? props.rules.includeUntimed : includeUntimed.value,
    limit: PAGE_SIZE,
  }
}

const { hasMore, loadingMore, applyPage, loadMore, ensureStreamFilled, onStreamScroll, reset } =
  useTimelinePaging({
    timeline,
    loading,
    fetchPage: (cursor) => getPhotoTimeline({ ...timelineQuery(), cursor }),
    afterLoad: loadDateNotes,
    isGrid: () => props.layout === 'grid',
    scrollRef,
    onError: (error) =>
      notify.fromError(error, { context: t('getPhotoTimeline' /* i18n: 获取照片时间线 */) }),
  })

async function load(): Promise<void> {
  const generation = ++loadGeneration
  reset()
  loading.value = true
  try {
    const result = await getPhotoTimeline(timelineQuery())
    if (generation !== loadGeneration) return
    timeline.value = result
    applyPage(result)
    await loadDateNotes()
  } catch (error) {
    if (generation === loadGeneration)
      notify.fromError(error, { context: t('getPhotoTimeline' /* i18n: 获取照片时间线 */) })
  } finally {
    if (generation === loadGeneration) loading.value = false
  }
  if (generation === loadGeneration) {
    await nextTick()
    ensureStreamFilled()
  }
}

async function runBackfill(): Promise<void> {
  backfilling.value = true
  try {
    const result = await backfillPhotos()
    notify.toast.success(
      t(
        'scannedName1PhotosName2DatesAnd' /* i18n: 已扫描 {name1} 张：补时间 {name2}，补位置 {name3} */,
        {
          name1: result.scanned,
          name2: result.takenAtUpdated,
          name3: result.gpsUpdated,
        },
      ),
    )
    await load()
  } catch (error) {
    notify.fromError(error, { context: t('backfillCaptureTime' /* i18n: 回填拍摄时间 */) })
  } finally {
    backfilling.value = false
  }
}

function openDay(date: string | null): void {
  emit('openDay', {
    date,
    includeAll: includeAll.value,
    categoryIds: props.categoryIds,
    tagIds: tagIds.value,
  })
}

async function reloadPreservingScroll(): Promise<void> {
  const top = scrollRef.value?.scrollTop ?? 0
  await load()
  await nextTick()
  if (scrollRef.value) scrollRef.value.scrollTop = top
}
watch(
  [
    includeAll,
    includeUntimed,
    year,
    month,
    tagIds,
    characterIds,
    personIds,
    () => props.type,
    () => props.categoryIds,
    () => props.scope,
    () => props.rules,
    () => props.hideFilters,
  ],
  () => {
    void load()
  },
  { deep: true },
)

watch(
  () =>
    effectiveScope.value === 'media'
      ? library.resourceRevision('image') + library.resourceRevision('video')
      : library.resourceRevision(effectiveScope.value),
  reloadPreservingScroll,
)

watch(
  () => library.watchRevision,
  async () => {
    const type = photoViewScopeFor(library.watchType)
    if (!type || (effectiveScope.value !== 'media' && type !== effectiveScope.value)) return
    await reloadPreservingScroll()
  },
)

onMounted(() => {
  readQuery()
  void load()
  void loadCharacters()
  void loadPersons()
  void loadTagOptions()
})
</script>

<style scoped lang="less">
.photo-timeline {
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.photo-timeline__filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sm-space-2);
  padding: var(--sm-space-2);
  flex-shrink: 0;
}

.photo-timeline__density {
  display: flex;
  gap: 3px;
  height: 24px;
  padding: 0 var(--sm-space-2) 4px;
  flex-shrink: 0;
}

.photo-timeline__density-item {
  min-width: 18px;
  border: 0;
  border-radius: 3px;
  background: var(--sm-color-bg-muted);
  color: var(--sm-color-text-muted);
  font-size: 10px;
  overflow: hidden;
  white-space: nowrap;
  cursor: pointer;

  &:hover {
    background: var(--sm-color-border);
    color: var(--sm-color-text);
  }
}

.photo-timeline__year,
.photo-timeline__month-filter {
  width: 100px;
}

.photo-timeline__category {
  width: 130px;
}

.photo-timeline__tags {
  min-width: 180px;
  flex: 1;
}

.photo-timeline__scroll {
  flex: 1;
  min-height: 0;
  overflow: auto;
  position: relative;
}

.photo-timeline__virtual-spacer {
  position: relative;
  width: 100%;
}

.photo-timeline__virtual-item {
  position: absolute;
  top: 0;
  right: 0;
  left: 0;
}

.photo-timeline__grid {
  flex: 1;
  min-height: 0;
}

.photo-timeline__month-section {
  position: relative;
}

.photo-timeline__month {
  position: relative;
  z-index: 2;
  margin: 0;
  padding: 10px 16px 6px;
  background: var(--sm-color-bg-page);
  font-size: 16px;
  font-weight: 600;
}

.photo-timeline__day-section {
  position: relative;
  padding: 0 16px 0 42px;

  &::before {
    position: absolute;
    top: 0;
    bottom: 0;
    left: 17px;
    width: 1px;
    background: color-mix(in srgb, var(--sm-color-border) 80%, transparent);
    content: '';
  }

  &::after {
    position: absolute;
    top: 18px;
    left: 12px;
    width: 9px;
    height: 9px;
    border: 2px solid var(--sm-color-bg-page);
    border-radius: 50%;
    background: var(--sm-color-accent);
    content: '';
  }
}

.photo-timeline__day-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sm-space-2);
  padding: 10px 0 6px;
}

.photo-timeline__day-label {
  font-size: 12px;
  color: var(--sm-color-text-muted);
}

.photo-timeline__day-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.photo-timeline__note {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 6px 10px;
  margin: 0 0 8px;
  padding: 8px 10px;
  border-left: 3px solid var(--sm-color-primary, #6366f1);
  background: var(--sm-color-bg-muted);
  border-radius: 4px;
  font-size: 12px;
  line-height: 1.5;

  strong {
    font-size: 13px;
  }

  p {
    flex-basis: 100%;
    margin: 0;
    color: var(--sm-color-text-muted);
    white-space: pre-wrap;
  }
}

.photo-timeline__note-location {
  color: var(--sm-color-text-muted);
}

.photo-timeline__row-wrap {
  margin-bottom: 6px;
}

.photo-timeline__total {
  padding: 16px;
  text-align: center;
  font-size: 12px;
  color: var(--sm-color-text-muted);
}

.photo-timeline__more {
  display: flex;
  justify-content: center;
  padding: 0 16px 24px;
}

.photo-timeline__skeleton {
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.photo-timeline__skeleton-row {
  display: block;
  height: 180px;
  border-radius: 6px;
  background: var(--sm-color-bg-muted);
}
</style>
