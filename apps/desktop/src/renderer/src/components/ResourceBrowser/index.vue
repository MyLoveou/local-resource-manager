<template>
  <div class="resource-browser">
    <BrowseControls
      v-if="!hideControls"
      :type="type"
      :status="status"
      :placeholder="searchPlaceholder"
    />
    <BatchFailureNotice
      :message="batchMessage"
      :failure-details="batchFailureDetails"
      :failure-groups="batchFailureGroups"
    />
    <div v-if="loading && items.length === 0" class="resource-browser__state">
      {{ t('loading' /* i18n: 加载中… */) }}
    </div>
    <div v-else-if="error && items.length === 0" class="resource-browser__state">
      <p>{{ t('failedToLoad' /* i18n: 加载失败 */) }}</p>
      <button type="button" class="resource-browser__retry" @click="reset">
        {{ t('retry' /* i18n: 重试 */) }}
      </button>
    </div>
    <EmptyGuide
      v-else-if="!loading && items.length === 0 && (total === 0 || !hasMore)"
      :hint="resolvedEmptyHint"
    />
    <ResourceCompactList
      v-else-if="viewOptions.layout === 'compact'"
      class="resource-browser__grid"
      :items="gridItems"
      :selected-ids="gridSelectedIds"
      :has-more="hasMore"
      :loading-more="loadingMore"
      @near-end="loadMore"
      @card-click="handleCardClick"
      @card-open="handleCardOpen"
      @card-menu="ctxMenu.openContextMenu"
    >
      <template #footer>
        <ResourceBrowserFooter
          :loading-more="loadingMore"
          :error="Boolean(error)"
          :has-more="hasMore"
          :total="total"
          @retry="loadMore"
        />
      </template>
    </ResourceCompactList>
    <JustifiedMediaGrid
      v-else-if="useJustified"
      class="resource-browser__grid"
      :tiles="justifiedTiles"
      :selected-ids="gridSelectedIds"
      :has-more="hasMore"
      :loading-more="loadingMore"
      :total="total"
      interactive="grid"
      @near-end="loadMore"
      @load-more="loadMore"
      @card-click="handleCardClick"
      @open="handleCardOpen"
      @select-intent="handleSelectIntent"
      @card-menu="ctxMenu.openContextMenu"
    />
    <VirtualGrid
      v-else
      class="resource-browser__grid"
      :items="gridItems"
      :selected-ids="gridSelectedIds"
      @near-end="loadMore"
      @card-click="handleCardClick"
      @card-open="handleCardOpen"
      @card-dbl-click="openSeriesPage"
      @card-menu="ctxMenu.openContextMenu"
    >
      <template #footer>
        <ResourceBrowserFooter
          :loading-more="loadingMore"
          :error="Boolean(error)"
          :has-more="hasMore"
          :total="total"
          @retry="loadMore"
        />
      </template>
    </VirtualGrid>
    <ResourceContextMenu
      :open="ctxMenu.menuOpen"
      :x="ctxMenu.menuX"
      :y="ctxMenu.menuY"
      :items="ctxMenu.menuItems"
      @select="ctxMenu.onContextMenuSelect"
      @close="ctxMenu.closeContextMenu"
    />
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, onMounted, onUnmounted, reactive, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import VirtualGrid from '@/components/VirtualGrid/index.vue'
import JustifiedMediaGrid from '@/components/JustifiedMediaGrid/index.vue'
import ResourceCompactList from '@/components/ResourceCompactList/index.vue'
import ResourceContextMenu from '@/components/ResourceContextMenu/index.vue'
import EmptyGuide from '@/components/EmptyGuide/index.vue'
import BatchFailureNotice from '@/components/ResourceBrowser/BatchFailureNotice.vue'
import ResourceBrowserFooter from '@/components/ResourceBrowser/ResourceBrowserFooter.vue'
import BrowseControls from '@/components/BrowseControls/index.vue'
import { useSelectedTypes } from '@/components/ResourceBrowser/useSelectedTypes'
import { useBrowseQueryStore } from '@/application/stores/browseQuery'
import { useViewOptionsStore } from '@/application/stores/viewOptions'
import { useResourceBrowserActions } from '@/hooks/useResourceBrowserActions'
import { useResourcePage } from '@/hooks/useResourcePage'
import { useResourceTiles } from '@/hooks/useResourceTiles'
import { useResourceContextMenu } from '@/hooks/useResourceContextMenu'
import { collectPrivateIds, collectTrashedIds, useResourceHandle } from '@/hooks/useResourceHandle'
import { useSelectionStore } from '@/application/stores/selection'
import { useLibraryStore, type LibraryInvalidation } from '@/application/stores/library'
import { useShellBatchStore } from '@/application/stores/shellBatch'
import {
  consumeKindOf,
  isCollectionCard,
  TYPE_PROFILES,
  type ResourceStatus,
  type ResourceType,
} from '@/domain'
import { capabilityFor } from '@/domain/capabilities'
import { buildBatchFailureReport, type BatchFailureEntry } from '@/domain/batchFailures'
import type { ResourceBatchAction } from '@/infrastructure/http'
import { PlayerByConsume } from '@/application/consume/players'
import { useImageViewerStore } from '@/application/stores/imageViewer'
import { useVideoPlayerStore } from '@/application/stores/videoPlayer'
import { useAudioPlayerStore } from '@/application/stores/audioPlayer'
import { useModelPreviewStore } from '@/application/stores/modelPreview'
import { storeToRefs } from 'pinia'
const BATCH_LIMIT = 200
const props = defineProps<{
  type?: ResourceType
  status?: ResourceStatus
  emptyHint: string
  /** 隐藏内置搜索与筛选控件，由外层页面提供 */
  hideControls?: boolean
  takenDate?: string
  untimed?: boolean
  timelineVisible?: boolean
  timelineMedia?: boolean
  includeCollectedOverride?: boolean
  categoryIdsOverride?: number[]
  ignoreUncategorized?: boolean
  tagIdsOverride?: number[]
  /** 独立标签页等场景覆盖共享搜索词；空串也是有效覆盖值。 */
  qOverride?: string
  /** 只浏览隐私库内容（需解锁态；批量操作为取消隐藏） */
  private?: boolean
}>()
const isTrash = computed(() => props.status === 'trashed')
const isPrivate = computed(() => props.private === true)
const selection = useSelectionStore()
const library = useLibraryStore()
const shellBatch = useShellBatchStore()
const browse = useBrowseQueryStore()
const viewOptions = useViewOptionsStore()
const session = computed(() => browse.ensure(props.type, props.status))
const searchPlaceholder = computed(() =>
  props.type
    ? t('searchInThisCategory' /* i18n: 在本类中搜索 */)
    : isTrash.value
      ? t('searchInRecycleBin' /* i18n: 在回收站中搜索 */)
      : t('filterResults' /* i18n: 在结果中筛选 */),
)
const resolvedEmptyHint = computed(() =>
  (props.qOverride ?? session.value.q).trim() || session.value.tagIds.length
    ? t(
        'noMatchesSearchScopeTitleAuthor' /* i18n: 无匹配 · 搜索范围：标题 / 作者 / 描述 / 分类 / 标签 / 文件名 */,
      )
    : props.emptyHint,
)
const { selectedIds, selectedId } = storeToRefs(selection)
const { batchMode, message: batchMessage, busy: batchBusy } = storeToRefs(shellBatch)
const { failureDetails: batchFailureDetails, failureGroups: batchFailureGroups } =
  storeToRefs(shellBatch)
const { items, total, hasMore, loading, loadingMore, error, reset, loadMore } = useResourcePage({
  type: () => props.type,
  status: () => props.status ?? 'active',
  q: () => props.qOverride ?? session.value.q,
  sort: () => session.value.sort,
  order: () => session.value.order,
  tagIds: () => props.tagIdsOverride ?? session.value.tagIds,
  characterIds: () => session.value.characterIds,
  personIds: () => session.value.personIds,
  categoryIds: () => props.categoryIdsOverride ?? session.value.categoryIds,
  uncategorized: () => (props.ignoreUncategorized === true ? false : session.value.uncategorized),
  includeCollected: () =>
    props.includeCollectedOverride === true ? true : viewOptions.includeCollected,
  takenDate: () => props.takenDate,
  untimed: () => props.untimed ?? false,
  timelineVisible: () => (props.timelineVisible === true ? true : undefined),
  timelineMedia: () => props.timelineMedia ?? false,
  private: () => props.private === true,
  media: () => session.value.media,
})
const { justifiedTiles, gridItems } = useResourceTiles(items)
const { batchResources } = useResourceHandle()
const imageViewer = useImageViewerStore()
const videoPlayer = useVideoPlayerStore()
const audioPlayer = useAudioPlayerStore()
const modelPreview = useModelPreviewStore()
const route = useRoute()
const router = useRouter()
function pagerFor(resourceType: ResourceType) {
  return {
    hasMore: () => hasMore.value,
    loadingMore: () => loadingMore.value,
    loadMore,
    imageIds: () => ids(resourceType),
  }
}
function typesForPager(): readonly ResourceType[] {
  return props.type ? [props.type] : TYPE_PROFILES.map((profile) => profile.type)
}
function unbindPagers(): void {
  for (const type of typesForPager()) {
    const kind = consumeKindOf(type)
    if (kind) PlayerByConsume[kind].unbindPager?.()
  }
}
const useJustified = computed(
  () => props.timelineMedia || capabilityFor(props.type)?.browseLayout === 'justified',
)
const gridSelectedIds = computed(() => {
  if (batchMode.value) return selectedIds.value
  return selectedId.value === null ? [] : [selectedId.value]
})
const selectableOrderedIds = computed(() =>
  items.value.flatMap((item) =>
    item.id !== undefined && !isCollectionCard(item) ? [item.id] : [],
  ),
)
/** 当前列表里能查到的标题；跨页全选拿不到时退回 #id 展示 */
function failureTitleFor(id: number): string | undefined {
  const item = items.value.find((row) => row.id === id)
  return !item || isCollectionCard(item) ? undefined : item.title
}
const { handleCardClick, handleCardOpen, handleSelectIntent, openSeriesPage } =
  useResourceBrowserActions({
    items,
    batchMode,
    selectedId,
    selectableIds: selectableOrderedIds,
    selection,
    router,
    playlistFor: ids,
    pagerFor,
  })
const ctxMenu = reactive(
  useResourceContextMenu({
    items,
    isTrash: () => isTrash.value,
    isPrivate: () => isPrivate.value,
    batchMode,
    openItem: (itemId) => handleCardOpen(itemId),
  }),
)
watch(
  () => route.query.select,
  (raw) => {
    const id = Number(raw)
    if (!Number.isFinite(id) || id <= 0) return
    selection.select(id)
  },
  {
    immediate: true,
  },
)
function ids(type: ResourceType): number[] {
  return items.value.flatMap((item) =>
    item.id !== undefined && !isCollectionCard(item) && item.type === type ? [item.id] : [],
  )
}
async function runBatch(
  action: ResourceBatchAction,
  tagNames?: string[],
  categoryIds?: number[],
  characterIds?: number[],
  personIds?: number[],
): Promise<boolean> {
  const ids = [...selectedIds.value]
  if (ids.length === 0) {
    batchMessage.value = t('noResourcesSelected' /* i18n: 没有选中的资源 */)
    return false
  }
  const live = shellBatch.ticket()
  batchBusy.value = true
  batchMessage.value = ''
  shellBatch.setFailures([], [])
  let ok = 0
  const failedItems: BatchFailureEntry[] = []
  try {
    for (let index = 0; index < ids.length; index += BATCH_LIMIT) {
      const result = await batchResources(
        action,
        ids.slice(index, index + BATCH_LIMIT),
        tagNames,
        categoryIds,
        characterIds,
        personIds,
      )
      ok += result.ok.length
      failedItems.push(...result.failed)
    }
    const failed = failedItems.length
    const scope: LibraryInvalidation = {
      resources: props.type ? [props.type] : true,
      home: true,
    }
    if (action === 'add_categories' || action === 'remove_categories') {
      scope.categories = props.type ? [props.type] : true
    }
    if (action === 'add_tags') scope.tags = true
    if (
      action === 'add_characters' ||
      action === 'remove_characters' ||
      action === 'add_persons' ||
      action === 'remove_persons'
    )
      scope.savedViews = true
    if (action === 'trash' || action === 'restore' || action === 'purge') {
      scope.collections = true
    }
    if (action === 'hide' || action === 'unhide') {
      scope.collections = true
      scope.categories = props.type ? [props.type] : true
    }
    library.invalidate(scope)
    if (!shellBatch.isLive(live)) return false
    const report = buildBatchFailureReport(failedItems, failureTitleFor)
    shellBatch.setFailures(report.shown, report.groups)
    if (action === 'add_tags') {
      batchMessage.value =
        failed > 0
          ? t('taggedName1ItemsName2Failed' /* i18n: 已为 {name1} 项添加标签，失败 {name2} 项 */, {
              name1: ok,
              name2: failed,
            })
          : t('taggedName1Items' /* i18n: 已为 {name1} 项添加标签 */, {
              name1: ok,
            })
      if (failed === 0) selection.clear()
    } else {
      if (failed === 0) shellBatch.exit()
      batchMessage.value =
        failed > 0
          ? t('doneName1FailedName2' /* i18n: 完成 {name1} 项，失败 {name2} 项 */, {
              name1: ok,
              name2: failed,
            })
          : t('completedName1Items' /* i18n: 已完成 {name1} 项 */, {
              name1: ok,
            })
    }
    return ok > 0 && failed === 0
  } catch (err) {
    if (!shellBatch.isLive(live)) return false
    shellBatch.setFailures([], [])
    batchMessage.value = t('bulkOperationFailed' /* i18n: 批量操作失败 */)
    console.error(err)
    return false
  } finally {
    if (shellBatch.isLive(live)) batchBusy.value = false
  }
}
async function selectAllTrash(): Promise<void> {
  const ids = await collectTrashedIds(BATCH_LIMIT)
  selection.setSelection(ids)
}
/** 隐私库内全选：跨页收集已隐藏资源，锁定态取不到（query 会 403/409）。 */
async function selectAllPrivate(): Promise<void> {
  selection.setSelection(await collectPrivateIds(BATCH_LIMIT))
}
async function emptyTrash(): Promise<void> {
  const live = shellBatch.ticket()
  batchBusy.value = true
  batchMessage.value = ''
  shellBatch.setFailures([], [])
  try {
    const ids = await collectTrashedIds(BATCH_LIMIT)
    const failedItems: BatchFailureEntry[] = []
    for (let i = 0; i < ids.length; i += BATCH_LIMIT) {
      const chunk = ids.slice(i, i + BATCH_LIMIT)
      const result = await batchResources('purge', chunk)
      failedItems.push(...result.failed)
    }
    const failed = failedItems.length
    library.invalidate({
      resources: true,
      categories: true,
      collections: true,
      home: true,
    })
    if (!shellBatch.isLive(live)) return
    shellBatch.exit()
    const report = buildBatchFailureReport(failedItems, failureTitleFor)
    shellBatch.setFailures(report.shown, report.groups)
    if (failed > 0) {
      batchMessage.value = t('name1ItemsFailedWhileEmptying' /* i18n: 清空时有 {name1} 项失败 */, {
        name1: failed,
      })
    }
  } catch (err) {
    if (!shellBatch.isLive(live)) return
    shellBatch.setFailures([], [])
    batchMessage.value = t('failedToEmptyRecycleBin' /* i18n: 清空回收站失败 */)
    console.error(err)
  } finally {
    if (shellBatch.isLive(live)) batchBusy.value = false
  }
}
watch(
  [isTrash, isPrivate, total, () => props.type],
  () => {
    shellBatch.bind({
      context: isPrivate.value ? 'private' : isTrash.value ? 'trash' : 'browse',
      pageType: props.type ?? null,
      emptyTrash,
      selectAll: isPrivate.value ? selectAllPrivate : selectAllTrash,
      runBatch,
    })
    shellBatch.setTotal(total.value)
  },
  {
    immediate: true,
  },
)
useSelectedTypes(selectedIds, items, shellBatch)
watch(
  () => props.type,
  (next, prev) => {
    if (prev != null && prev !== next) {
      const kind = consumeKindOf(prev)
      if (kind) PlayerByConsume[kind].close()
      shellBatch.exit()
    }
  },
)
watch(
  () => [hasMore.value, loadingMore.value] as const,
  () => {
    imageViewer.notifyPager()
  },
)
watch(
  () => [imageViewer.visible, imageViewer.currentId, items.value, hasMore.value] as const,
  () => {
    if (!imageViewer.visible) return
    const imageIds = ids('image')
    imageViewer.syncPlaylist(imageIds)
    const current = imageViewer.currentId
    if (current == null) return
    if (!imageIds.includes(current)) {
      imageViewer.close()
      return
    }
    const pos = imageIds.indexOf(current)
    if (pos >= imageIds.length - 2 && hasMore.value) {
      void loadMore()
    }
  },
)
function onGlobalKeydown(event: KeyboardEvent): void {
  if (event.key !== 'Escape' || !batchMode.value) return
  if (
    imageViewer.visible ||
    videoPlayer.visible ||
    audioPlayer.visible ||
    modelPreview.visible ||
    document.querySelector('.n-modal, .n-drawer')
  ) {
    return
  }
  shellBatch.exit()
}
onMounted(() => {
  window.addEventListener('keydown', onGlobalKeydown)
})
onUnmounted(() => {
  window.removeEventListener('keydown', onGlobalKeydown)
  unbindPagers()
  if (imageViewer.visible) imageViewer.close()
  shellBatch.unbind()
  const kind = props.type ? consumeKindOf(props.type) : undefined
  if (kind) PlayerByConsume[kind].close()
})
</script>

<style scoped lang="less">
.resource-browser {
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.resource-browser__grid {
  flex: 1;
  min-height: 0;
  padding: var(--sm-space-3) var(--sm-space-5) var(--sm-space-5);
}

.resource-browser__state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--sm-space-3);
  height: 100%;
  color: var(--sm-color-text-muted);
}

.resource-browser__retry {
  border: 1px solid var(--sm-color-border);
  background: var(--sm-color-bg-surface);
  color: var(--sm-color-text);
  padding: 6px var(--sm-space-3);
  border-radius: var(--sm-radius-control);
  cursor: pointer;
}
</style>
