<template>
  <aside class="info-panel" :style="{ width: `${panelWidth}px`, flexBasis: `${panelWidth}px` }">
    <div
      class="info-panel-resizer"
      role="separator"
      aria-orientation="vertical"
      tabindex="0"
      :aria-label="t('resizeInfoPanel' /* i18n: 拖动调整元数据面板宽度 */)"
      :aria-valuemax="maxWidth"
      :aria-valuenow="panelWidth"
      @pointerdown="start"
      @pointermove="move"
      @pointerup="end"
      @pointercancel="end"
      @keydown="onKey"
    />
    <div v-if="resource && resource.id === selectedId" class="info-panel-content">
      <div class="info-panel-tabs">
        <button
          v-for="tab in inspectorTabs"
          :key="tab.value"
          type="button"
          class="info-panel-tab"
          :class="{ 'info-panel-tab--active': inspectorTab === tab.value }"
          @click="inspectorTab = tab.value"
        >
          {{ tab.label }}
        </button>
      </div>
      <div class="info-panel-body">
        <InfoPanelDetailTab
          v-if="inspectorTab === 'detail'"
          :key="resource.id"
          :resource="resource"
          :season="selection.season ?? resource.seasons?.[0]?.seasonNumber ?? 1"
          :draft="draft"
          :todos="todosState"
          :state="detailState"
          :actions="detailActions"
        />
        <InfoPanelRelationTab
          v-else-if="inspectorTab === 'relation'"
          :key="resource.id"
          :draft="draft"
          :state="relationState"
          :actions="relationActions"
        />
        <InfoPanelAITab
          v-else
          :key="resource.id"
          :resource="resource"
          :can-find-similar="canFindSimilar"
          @similar="openSimilar"
          @open-ai="openAICenter"
          @tags-applied="reloadResource"
        />
      </div>
      <InfoPanelFooter v-if="inspectorTab !== 'ai'" :state="footerState" :actions="footerActions" />
      <EditResourceModal
        :show="editOpen"
        :draft="draft"
        :category-options="categoryOptions"
        :cover-url="modalCoverUrl"
        :saving="saving"
        :allow-cover="canChangeCover"
        :show-taken-at="isImage"
        @update:show="onModalShow"
        @save="saveModal"
        @cancel="cancelModal"
        @pick-cover="pickCoverForModal"
      />
      <InfoPanelCollectionsModal
        :show="collectionOpen"
        :resource-id="resource?.id ?? null"
        @update:show="collectionOpen = $event"
      />
      <ScrapeConfirmQueue
        v-model:show="scrapeOpen"
        :resource-ids="scrapeIds"
        :force="scrapeForce"
        :prefer-latest="scrapePreferLatest"
        :allow-query="wantsScrapeQuery"
        :query-placeholder="scrapeQueryPlaceholder"
        :query-empty-hint="scrapeQueryEmptyHint"
        :initial-query="scrapeQueryHint"
        @applied="onScrapeApplied"
      />
    </div>
    <div v-else class="info-panel-empty">
      {{ t('noResourceSelected' /* i18n: 未选择资源 */) }}
    </div>
  </aside>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import EditResourceModal from '@/components/EditResourceModal/index.vue'
import InfoPanelDetailTab from '@/components/InfoPanel/InfoPanelDetailTab.vue'
import ScrapeConfirmQueue from '@/components/ScrapeConfirmQueue/index.vue'
import InfoPanelCollectionsModal from './InfoPanelCollectionsModal.vue'
import InfoPanelAITab from './InfoPanelAITab.vue'
import InfoPanelRelationTab from './InfoPanelRelationTab.vue'
import InfoPanelFooter from './InfoPanelFooter.vue'
import { getCategoryTree, getResource, invalidateResourceCache } from '@/infrastructure/http'
import { getAudioTracks } from '@/infrastructure/http/audio'
import { useSelectionStore } from '@/application/stores/selection'
import { useLibraryStore } from '@/application/stores/library'
import { useCategoryTreeStore } from '@/application/stores/categoryTree'
import { useInfoPanelTodos } from '@/hooks/useInfoPanelTodos'
import { useInfoPanelRelations } from '@/hooks/useInfoPanelRelations'
import { useInfoPanelDraft } from '@/hooks/useInfoPanelDraft'
import { useInfoPanelWidth } from '@/hooks/useInfoPanelWidth'
import { useInfoPanelActions } from '@/hooks/useInfoPanelActions'
import { useInfoPanelSelection } from '@/hooks/useInfoPanelSelection'
import { storeToRefs } from 'pinia'
import { FILE_ROLE } from '@/domain'
import { capabilityFor } from '@/domain/capabilities'
import type { CategoryNode, Resource } from '@/domain'
import type {
  InfoPanelDetailActions,
  InfoPanelDetailState,
  InfoPanelFooterActions,
  InfoPanelFooterState,
  InfoPanelRelationActions,
  InfoPanelRelationState,
  InfoPanelTodosState,
} from './types'
const selection = useSelectionStore()
const library = useLibraryStore()
const categoryStore = useCategoryTreeStore()
const { selectedId } = storeToRefs(selection)
const resource = ref<Resource | null>(null)
const captureSelection = useInfoPanelSelection(selectedId, resource)
const canFindSimilar = computed(() => capabilityFor(resource.value?.type)?.ai === true)
const errorMessage = ref('')
const categories = ref<CategoryNode[]>([])
const inspectorTab = ref<'detail' | 'relation' | 'ai'>('detail')
const router = useRouter()
const inspectorTabs = [
  {
    value: 'detail',
    label: t('details' /* i18n: 详情 */),
  },
  {
    value: 'relation',
    label: t('linked' /* i18n: 关联 */),
  },
  {
    value: 'ai',
    label: 'AI',
  },
] as const
const {
  todoInput,
  todoBusy,
  noteTitle,
  noteContent,
  noteBusy,
  workNotes,
  onTodoAddEnter,
  onTodoRenameEnter,
  renameTodoFromEvent,
  toggleTodo,
  removeTodoRow,
  addNote,
  removeNote,
} = useInfoPanelTodos({
  captureSelection,
  resource,
  errorMessage,
})
const {
  characterBusy,
  characterOptions,
  personBusy,
  personOptions,
  personRoles,
  roleBusy,
  characterIds,
  personIds,
  loadCharacterOptions,
  loadPersonOptions,
  setRole,
  setCharacter,
  updatePersons,
  updateCharacters,
} = useInfoPanelRelations({ captureSelection, resource })
const {
  draft,
  dirty,
  saving,
  editOpen,
  canChangeCover,
  modalCoverUrl,
  categoryOptions,
  applyResourceToDraft,
  commitTagInput,
  removeTag,
  savePanel,
  openModal,
  saveModal,
  cancelModal,
  onModalShow,
  pickCoverImmediate,
  pickCoverForModal,
} = useInfoPanelDraft({
  captureSelection,
  resource,
  errorMessage,
  categories,
})
const {
  moreOptions,
  isImage,
  isVideo,
  isShellOpen,
  canShellOpen,
  shellBusy,
  shellActionLabel,
  wantsScrapeQuery,
  scrapeQueryPlaceholder,
  scrapeQueryEmptyHint,
  scrapeQuery,
  scrapeOpen,
  scrapeIds,
  scrapeForce,
  scrapePreferLatest,
  scrapeQueryHint,
  onScrapeApplied,
  avBusy,
  recognizeAvMetadata,
  timelineBusy,
  mapBusy,
  toggleTimeline,
  toggleMap,
  openViewerFromCover,
  reloadResource,
  deleting,
  handleDelete,
  handleRestore,
  handlePurge,
  thumbnailBusy,
  rebuildCurrentThumbnail,
  onMoreSelect,
  onOpenDefault,
  collectionOpen,
} = useInfoPanelActions({
  captureSelection,
  resource,
  errorMessage,
  applyResourceToDraft,
  canChangeCover,
  pickCoverImmediate,
})
let loadGen = 0
const audioTrackCount = ref(0)
const todosState = computed<InfoPanelTodosState>(() => ({
  input: todoInput.value,
  busy: todoBusy.value,
  noteTitle: noteTitle.value,
  noteContent: noteContent.value,
  noteBusy: noteBusy.value,
  notes: workNotes.value,
}))
const detailState = computed<InfoPanelDetailState>(() => ({
  timelineBusy: timelineBusy.value,
  mapBusy: mapBusy.value,
  audioTrackCount: audioTrackCount.value,
  avBusy: avBusy.value,
}))
const detailActions: InfoPanelDetailActions = {
  refresh: () => void reloadResource(),
  recognizeAv: () => void recognizeAvMetadata(),
  setMagnets: (value) => {
    draft.magnetsText = value
  },
  selectSeason: (value) => selection.selectSeason(value),
  setSynopsis: (value) => {
    draft.synopsis = value
  },
  setDescription: (value) => {
    draft.description = value
  },
  setAuthor: (value) => {
    draft.author = value
  },
  setTakenAtLocal: (value) => {
    draft.takenAtLocal = value
  },
  openViewer: openViewerFromCover,
  toggleTimeline: (value) => void toggleTimeline(value),
  toggleMap: (value) => void toggleMap(value),
  setTodoInput: (value) => {
    todoInput.value = value
  },
  todoAddEnter: onTodoAddEnter,
  todoRenameEnter: onTodoRenameEnter,
  todoRenameBlur: renameTodoFromEvent,
  toggleTodo: (todo, done) => void toggleTodo(todo, done),
  removeTodo: (todo) => void removeTodoRow(todo),
  setNoteTitle: (value) => {
    noteTitle.value = value
  },
  setNoteContent: (value) => {
    noteContent.value = value
  },
  addNote: () => void addNote(),
  removeNote: (id) => void removeNote(id),
}
const relationState = computed<InfoPanelRelationState>(() => ({
  categoryOptions: categoryOptions.value,
  characterOptions: characterOptions.value,
  characterIds: characterIds.value,
  characterBusy: characterBusy.value,
  personOptions: personOptions.value,
  personIds: personIds.value,
  personBusy: personBusy.value,
  personRoles: personRoles.value,
  roleBusy: roleBusy.value,
  resourceType: resource.value?.type,
}))
const relationActions: InfoPanelRelationActions = {
  setRating: (value) => {
    draft.ratingStars = value
  },
  setCategoryIds: (value) => {
    draft.categoryIds = value
  },
  setTagInput: (value) => {
    draft.tagInput = value
  },
  removeTag,
  commitTag: commitTagInput,
  updateCharacters: (value) => void updateCharacters(value),
  updatePersons: (value) => void updatePersons(value),
  setRole: (personId, role) => void setRole(personId, role),
  setCharacter: (personId, character) => void setCharacter(personId, character),
}
const footerState = computed<InfoPanelFooterState>(() => ({
  saving: saving.value,
  dirty: dirty.value,
  canRebuildThumbnail: isImage.value,
  thumbnailBusy: thumbnailBusy.value,
  needsScrapeQuery: wantsScrapeQuery.value,
  scrapeQueryPlaceholder: scrapeQueryPlaceholder.value,
  scrapeQuery: scrapeQuery.value,
  isShellOpen: isShellOpen.value,
  canShellOpen: canShellOpen.value,
  shellBusy: shellBusy.value,
  shellActionLabel: shellActionLabel.value,
  moreOptions: moreOptions.value,
  deleting: deleting.value,
  resourceStatus: resource.value?.status ?? '',
  errorMessage: errorMessage.value,
}))
const footerActions: InfoPanelFooterActions = {
  save: () => void savePanel(),
  rebuildThumbnail: () => void rebuildCurrentThumbnail(),
  updateScrapeQuery: (value) => {
    scrapeQuery.value = value
  },
  openDefault: onOpenDefault,
  edit: openModal,
  more: onMoreSelect,
  delete: () => void handleDelete(),
  restore: () => void handleRestore(),
  purge: () => void handlePurge(),
}

// 多音轨是视频才有的信息；ffprobe 现查，失败就当作 1 条（不显示）
watch(
  () => {
    const files = resource.value?.files ?? []
    const primary = files.find((f) => f.role === FILE_ROLE.PRIMARY) ?? files[0]
    return [resource.value?.id, primary?.id, isVideo.value] as const
  },
  async ([rid, fid, video]) => {
    audioTrackCount.value = 0
    if (!video || rid == null || fid == null) return
    try {
      const tracks = await getAudioTracks(rid, fid)
      if (resource.value?.id === rid) audioTrackCount.value = tracks.length
    } catch {
      audioTrackCount.value = 0
    }
  },
  {
    immediate: true,
  },
)
watch(
  () => (resource.value ? categoryStore.trees[resource.value.type] : undefined),
  (tree) => {
    if (tree) categories.value = tree
  },
  {
    deep: true,
  },
)
watch(
  selectedId,
  async (id) => {
    const gen = ++loadGen
    errorMessage.value = ''
    cancelModal()
    resource.value = null
    categories.value = []
    scrapeOpen.value = false
    collectionOpen.value = false
    todoInput.value = ''
    noteTitle.value = ''
    noteContent.value = ''
    scrapeQuery.value = ''
    scrapeQueryHint.value = ''
    if (id === null) return
    try {
      const row = await getResource(id)
      if (gen !== loadGen || selectedId.value !== id) return
      resource.value = row
      applyResourceToDraft(row)
      void getCategoryTree(row.type)
        .then((cats) => {
          if (gen === loadGen && selectedId.value === id) categories.value = cats
        })
        .catch(console.error)
    } catch (error) {
      if (gen !== loadGen) return
      resource.value = null
      errorMessage.value = t('failedToLoadDetails' /* i18n: 加载详情失败 */)
      console.error(error)
    }
  },
  {
    immediate: true,
  },
)
watch(
  () => (resource.value ? library.resourceRevision(resource.value.type) : undefined),
  async (revision, previous) => {
    const target = captureSelection()
    if (
      !target ||
      revision === undefined ||
      previous === undefined ||
      editOpen.value ||
      dirty.value
    )
      return
    const { id } = target
    invalidateResourceCache(id)
    const gen = ++loadGen
    try {
      const row = await getResource(id)
      if (gen !== loadGen || !target.isCurrent() || editOpen.value || dirty.value) return
      resource.value = row
      applyResourceToDraft(row)
    } catch (error) {
      if (gen !== loadGen) return
      console.error(error)
    }
  },
)
watch(
  () => (resource.value ? library.categoryRevision(resource.value.type) : 0),
  () => {
    const type = resource.value?.type
    if (type) void categoryStore.load(type, true)
  },
)
function openAICenter(): void {
  void router.push({
    path: '/ai',
    query: {
      tab: 'search',
    },
  })
}
function openSimilar(): void {
  if (resource.value?.id == null || !canFindSimilar.value) return
  void router.push({
    path: '/ai',
    query: {
      tab: 'similar',
      resourceId: String(resource.value.id),
    },
  })
}
const { panelWidth, maxWidth, start, move, end, onKey } = useInfoPanelWidth()
onMounted(() => {
  void Promise.all([loadCharacterOptions(), loadPersonOptions()])
})
</script>

<style scoped lang="less">
.info-panel {
  position: relative;
  flex: 0 0 auto;
  width: 300px;
  min-width: 0;
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
  box-sizing: border-box;
  background: var(--sm-color-bg-surface);
  color: var(--sm-color-text);
  border-left: 1px solid var(--sm-color-border);
  padding: var(--sm-space-4);
  overflow: hidden;
}

.info-panel-resizer {
  position: absolute;
  top: 0;
  bottom: 0;
  left: 0;
  z-index: 5;
  width: 6px;
  cursor: col-resize;
  touch-action: none;
  outline: none;
}
.info-panel-resizer::after {
  content: '';
  position: absolute;
  top: 0;
  bottom: 0;
  left: 0;
  width: 1px;
  background: transparent;
  transition: background-color 0.12s ease;
}
.info-panel-resizer:hover::after,
.info-panel-resizer:focus-visible::after {
  background: var(--sm-color-primary);
}

.info-panel-content {
  flex: 1;
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.info-panel-tabs {
  display: flex;
  flex-shrink: 0;
  gap: 2px;
  padding-bottom: 0;
  border-bottom: 1px solid var(--sm-color-border);
}

.info-panel-tab {
  position: relative;
  height: 34px;
  padding: 0 10px;
  border: 0;
  border-radius: 0;
  background: transparent;
  color: var(--sm-color-text-muted);
  font: inherit;
  font-size: var(--sm-font-sm);
  cursor: pointer;
}

.info-panel-tab:hover {
  color: var(--sm-color-text);
}

.info-panel-tab--active {
  color: var(--sm-color-primary);
  font-weight: 600;
}

.info-panel-tab--active::after {
  position: absolute;
  right: 8px;
  bottom: -1px;
  left: 8px;
  height: 2px;
  background: var(--sm-color-primary);
  content: '';
}

.info-panel-body {
  flex: 1;
  min-width: 0;
  min-height: 0;
  overflow: auto;
  padding-top: var(--sm-space-2);
}

.info-panel-body :deep(.n-input),
.info-panel-body :deep(.n-select),
.info-panel-body :deep(.n-base-selection) {
  width: 100%;
  max-width: 100%;
}

.info-panel-footer {
  flex-shrink: 0;
  min-width: 0;
  padding-top: var(--sm-space-3);
  margin-top: var(--sm-space-2);
  border-top: 1px solid var(--sm-color-border);
  background: var(--sm-color-bg-surface);
}

.info-panel-empty {
  color: var(--sm-color-text-muted);
}
</style>
