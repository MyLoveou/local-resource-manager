<template>
  <aside class="info-panel">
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
          :resource="resource"
          :season="selection.season ?? resource.seasons?.[0]?.seasonNumber ?? 1"
          :synopsis="draft.synopsis"
          :description="draft.description"
          :author="draft.author"
          :taken-at-local="draft.takenAtLocal"
          :todo-input="todoInput"
          :todo-busy="todoBusy"
          :note-title="noteTitle"
          :note-content="noteContent"
          :note-busy="noteBusy"
          :work-notes="workNotes"
          :timeline-busy="timelineBusy"
          :map-busy="mapBusy"
          :audio-track-count="audioTrackCount"
          :av-busy="avBusy"
          @refresh="reloadResource"
          @recognize-av="recognizeAvMetadata"
          @update:season="selection.selectSeason"
          @update:synopsis="draft.synopsis = $event"
          @update:description="draft.description = $event"
          @update:author="draft.author = $event"
          @update:taken-at-local="draft.takenAtLocal = $event"
          @open-viewer="openViewerFromCover"
          @toggle-timeline="toggleTimeline"
          @toggle-map="toggleMap"
          @update:todo-input="todoInput = $event"
          @todo-add-enter="onTodoAddEnter"
          @todo-rename-enter="onTodoRenameEnter"
          @todo-rename-blur="renameTodoFromEvent"
          @toggle-todo="toggleTodo"
          @remove-todo="removeTodoRow"
          @update:note-title="noteTitle = $event"
          @update:note-content="noteContent = $event"
          @add-note="addNote"
          @remove-note="removeNote"
        />
        <InfoPanelRelationTab
          v-else-if="inspectorTab === 'relation'"
          :rating="draft.ratingStars"
          :category-options="categoryOptions"
          :category-ids="draft.categoryIds"
          :tag-names="draft.tagNames"
          :tag-input="draft.tagInput"
          :character-options="characterOptions"
          :character-ids="characterIds"
          :character-busy="characterBusy"
          :person-options="personOptions"
          :person-ids="personIds"
          :person-busy="personBusy"
          :person-roles="personRoles"
          :role-busy="roleBusy"
          :resource-type="resource?.type"
          @update:person-role="setRole"
          @update:person-character="setCharacter"
          @update:rating="draft.ratingStars = $event"
          @update:category-ids="draft.categoryIds = $event"
          @update:tag-input="draft.tagInput = $event"
          @remove-tag="removeTag"
          @commit-tag="commitTagInput"
          @update:characters="(value) => void updateCharacters(value)"
          @update:persons="(value) => void updatePersons(value)"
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
      <InfoPanelFooter
        v-if="inspectorTab !== 'ai'"
        :saving="saving"
        :dirty="dirty"
        :can-rebuild-thumbnail="isImage"
        :thumbnail-busy="thumbnailBusy"
        :needs-scrape-query="wantsScrapeQuery"
        :scrape-query-placeholder="scrapeQueryPlaceholder"
        :scrape-query="scrapeQuery"
        :is-shell-open="isShellOpen"
        :can-shell-open="canShellOpen"
        :shell-busy="shellBusy"
        :shell-action-label="shellActionLabel"
        :more-options="moreOptions"
        :deleting="deleting"
        :resource-status="resource.status"
        :error-message="errorMessage"
        @save="savePanel"
        @rebuild-thumbnail="rebuildCurrentThumbnail"
        @update:scrape-query="scrapeQuery = $event"
        @open-default="onOpenDefault"
        @edit="openModal"
        @more="onMoreSelect"
        @delete="handleDelete"
        @restore="handleRestore"
        @purge="handlePurge"
      />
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
import { useInfoPanelActions } from '@/hooks/useInfoPanelActions'
import { useInfoPanelSelection } from '@/hooks/useInfoPanelSelection'
import { storeToRefs } from 'pinia'
import { FILE_ROLE } from '@/domain'
import { capabilityFor } from '@/domain/capabilities'
import type { CategoryNode, Resource } from '@/domain'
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
onMounted(() => {
  void loadCharacterOptions()
  void loadPersonOptions()
})
</script>

<style scoped lang="less">
.info-panel {
  flex: 0 0 300px;
  width: 300px;
  max-width: 300px;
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

.info-panel-ai-empty {
  color: var(--sm-color-text-muted);
  font-size: 12px;
  line-height: 1.6;

  p {
    margin: 8px 0 12px;
  }
}

.info-panel-ai-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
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

.info-panel-characters {
  margin-top: 8px;
}

.info-panel-season {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-top: 8px;
}

.info-panel-episode {
  display: block;
  width: 100%;
  text-align: left;
  font-size: 12px;
  padding: 6px 8px;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-surface);
  color: var(--sm-color-text);
  cursor: pointer;
}

.info-panel-episode:hover {
  background: var(--sm-color-bg-page);
}

.info-panel-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
  margin-top: 4px;
  min-width: 0;
}

.info-panel-tags :deep(.n-tag) {
  max-width: 100%;
  height: auto;
  white-space: normal;
  overflow-wrap: anywhere;
}

.info-panel-error {
  color: #b91c1c;
  margin: 8px 0 0;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.info-panel-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
</style>
