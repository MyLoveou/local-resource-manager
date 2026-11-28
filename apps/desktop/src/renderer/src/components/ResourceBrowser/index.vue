<template>
  <div class="resource-browser">
    <BrowseControls
      v-if="!hideControls"
      :type="type"
      :status="status"
      :placeholder="searchPlaceholder"
    />
    <p v-if="batchMessage" class="resource-browser__hint">
      {{ batchMessage }}
    </p>
    <div v-if="loading && items.length === 0" class="resource-browser__state">
      {{ t('069aa5c9b5a69ca9') }}
    </div>
    <div v-else-if="error && items.length === 0" class="resource-browser__state">
      <p>{{ t('3fbe92d3df9e69a8') }}</p>
      <button type="button" class="resource-browser__retry" @click="reset">
        {{ t('a1b7385e20997749') }}
      </button>
    </div>
    <EmptyGuide v-else-if="!loading && total === 0" :hint="resolvedEmptyHint" />
    <!-- 根据类型判断显示什么资源 --->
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
    />
    <VirtualGrid
      v-else
      class="resource-browser__grid"
      :items="gridItems"
      :selected-ids="gridSelectedIds"
      @near-end="loadMore"
      @card-click="handleCardClick"
      @card-dbl-click="openSeriesPage"
    >
      <template #footer>
        <span v-if="loadingMore">{{ t('069aa5c9b5a69ca9') }}</span>
        <button
          v-else-if="error && items.length > 0"
          type="button"
          class="resource-browser__retry"
          @click="loadMore"
        >
          {{ t('38729dbc5201ec49') }}
        </button>
        <span v-else-if="!hasMore && total > 0">{{ t('e8ebf6ac2b49613b') }} {{ total }} 项</span>
      </template>
    </VirtualGrid>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, onMounted, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import VirtualGrid from '@/components/VirtualGrid/index.vue'
import JustifiedMediaGrid from '@/components/JustifiedMediaGrid/index.vue'
import EmptyGuide from '@/components/EmptyGuide/index.vue'
import BrowseControls from '@/components/BrowseControls/index.vue'
import { useBrowseQueryStore } from '@/application/stores/browseQuery'
import { useViewOptionsStore } from '@/application/stores/viewOptions'
import { useResourcePage } from '@/hooks/useResourcePage'
import { useResourceHandle } from '@/hooks/useResourceHandle'
import { useSelectionStore } from '@/application/stores/selection'
import { useLibraryStore, type LibraryInvalidation } from '@/application/stores/library'
import { useShellBatchStore } from '@/application/stores/shellBatch'
import { getResources, resolveCardImageUrl } from '@/infrastructure/http'
import {
  consumeKindOf,
  isCollectionCard,
  TYPE_PROFILES,
  type PhotoTile,
  type ResourceStatus,
  type ResourceType,
} from '@/domain'
import type { ResourceBatchAction } from '@/infrastructure/http'
import { openResource } from '@/infrastructure/consume/consumeResource'
import { PlayerByConsume } from '@/infrastructure/consume/players'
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
}>()
const isTrash = computed(() => props.status === 'trashed')
const selection = useSelectionStore()
const library = useLibraryStore()
const shellBatch = useShellBatchStore()
const browse = useBrowseQueryStore()
const viewOptions = useViewOptionsStore()
const session = computed(() => browse.ensure(props.type, props.status))
const searchPlaceholder = computed(() =>
  props.type
    ? t('c5e72ee58a7fa0a8')
    : isTrash.value
      ? t('55132e7b860a1919')
      : t('b46d72ad8a6bff81'),
)
const resolvedEmptyHint = computed(() =>
  session.value.q.trim() || session.value.tagIds.length ? t('fddca53e3a773ecc') : props.emptyHint,
)
const { selectedIds, selectedId } = storeToRefs(selection)
const { batchMode, message: batchMessage, busy: batchBusy } = storeToRefs(shellBatch)
const { items, total, hasMore, loading, loadingMore, error, reset, loadMore } = useResourcePage({
  type: () => props.type,
  status: () => props.status ?? 'active',
  q: () => session.value.q,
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
})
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
const useJustified = computed(() => props.type === 'image' || props.timelineMedia === true)
const gridSelectedIds = computed(() => {
  if (batchMode.value) return selectedIds.value
  return selectedId.value === null ? [] : [selectedId.value]
})
const selectableOrderedIds = computed(() =>
  items.value.flatMap((item) =>
    item.id !== undefined && !isCollectionCard(item) ? [item.id] : [],
  ),
)
function handleCardClick(event: MouseEvent, itemId: number | undefined): void {
  if (itemId === undefined) return
  const item = items.value.find((row) => row.id === itemId)
  // 合集卡：点击进入成员页
  if (item && isCollectionCard(item)) {
    void router.push(`/collections/${item.id}`)
    return
  }
  if (batchMode.value) {
    if (event.shiftKey) {
      selection.selectRange(selectableOrderedIds.value, itemId)
    } else {
      selection.toggle(itemId)
    }
    return
  }
  if (selection.selectedId === itemId) {
    if (!item) return
    if (openSeriesPage(itemId)) return
    void openResource(item, {
      playlist: ids(item.type),
      pager: pagerFor(item.type),
    })
    return
  }
  selection.select(itemId)
}
function openSeriesPage(itemId: number | undefined): boolean {
  const item = items.value.find((row) => row.id === itemId)
  if (!item || isCollectionCard(item)) return false
  if (item.type !== 'anime' && item.type !== 'av') return false
  void router.push(`/series/${itemId}`)
  return true
}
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
    batchMessage.value = t('727394353f6aa5ee')
    return false
  }
  const live = shellBatch.ticket()
  batchBusy.value = true
  batchMessage.value = ''
  let ok = 0
  let failed = 0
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
      failed += result.failed.length
    }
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
    library.invalidate(scope)
    if (!shellBatch.isLive(live)) return false
    if (action === 'add_tags') {
      batchMessage.value =
        failed > 0
          ? t('ae48bf43e4bf192e', {
              name1: ok,
              name2: failed,
            })
          : t('34109c2909ba6221', {
              name1: ok,
            })
      if (failed === 0) selection.clear()
    } else {
      if (failed === 0) shellBatch.exit()
      batchMessage.value =
        failed > 0
          ? t('8011b10bd9d14233', {
              name1: ok,
              name2: failed,
            })
          : t('c73167b0bad9dc04', {
              name1: ok,
            })
    }
    return ok > 0 && failed === 0
  } catch (err) {
    if (!shellBatch.isLive(live)) return false
    batchMessage.value = t('28d9648850f997ee')
    console.error(err)
    return false
  } finally {
    if (shellBatch.isLive(live)) batchBusy.value = false
  }
}
async function collectTrashedIds(): Promise<number[]> {
  const ids: number[] = []
  let afterCreatedAt: string | undefined
  let afterId: number | undefined
  for (;;) {
    const page = await getResources({
      status: 'trashed',
      limit: BATCH_LIMIT,
      afterCreatedAt,
      afterId,
    })
    ids.push(...page.items.flatMap((item) => (item.id === undefined ? [] : [item.id])))
    if (!page.hasMore || page.items.length === 0) break
    afterCreatedAt = page.nextCreatedAt ?? page.items[page.items.length - 1]?.createdAt ?? undefined
    afterId = page.nextId ?? page.items[page.items.length - 1]?.id
    if (afterId === undefined) break
  }
  return ids
}
async function selectAllTrash(): Promise<void> {
  const ids = await collectTrashedIds()
  selection.setSelection(ids)
}
async function emptyTrash(): Promise<void> {
  const live = shellBatch.ticket()
  batchBusy.value = true
  batchMessage.value = ''
  try {
    const ids = await collectTrashedIds()
    let failed = 0
    for (let i = 0; i < ids.length; i += BATCH_LIMIT) {
      const chunk = ids.slice(i, i + BATCH_LIMIT)
      const result = await batchResources('purge', chunk)
      failed += result.failed.length
    }
    library.invalidate({
      resources: true,
      categories: true,
      collections: true,
      home: true,
    })
    if (!shellBatch.isLive(live)) return
    shellBatch.exit()
    if (failed > 0) {
      batchMessage.value = t('3b346caa0aa7584a', {
        name1: failed,
      })
    }
  } catch (err) {
    if (!shellBatch.isLive(live)) return
    batchMessage.value = t('b55addbfce48f92e')
    console.error(err)
  } finally {
    if (shellBatch.isLive(live)) batchBusy.value = false
  }
}
watch(
  [isTrash, total],
  () => {
    shellBatch.bind({
      context: isTrash.value ? 'trash' : 'browse',
      emptyTrash,
      selectAll: selectAllTrash,
      runBatch,
    })
    shellBatch.setTotal(total.value)
  },
  {
    immediate: true,
  },
)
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
const justifiedTiles = computed<PhotoTile[]>(() =>
  items.value.flatMap((item) => {
    if (item.id === undefined || isCollectionCard(item)) return []
    const primary = item.files?.find((file) => file.role === 'primary')
    return [
      {
        id: item.id,
        title: item.title,
        kind: item.type === 'video' ? 'video' : 'image',
        width: primary?.width ?? null,
        height: primary?.height ?? null,
        duration: primary?.duration ?? null,
        thumbnailPath: item.thumbnailPath ?? null,
        takenAt: primary?.exifTakenAt ?? null,
      },
    ]
  }),
)
const gridItems = computed(() =>
  items.value.flatMap((item) => {
    if (item.id === undefined) return []
    if (isCollectionCard(item)) {
      return [
        {
          id: item.id,
          title: item.title,
          coverUrl: resolveCardImageUrl(item),
          badge: t('b6c7fc58a1a46742', {
            name1: item.memberCount,
          }),
          selectable: false,
        },
      ]
    }
    return [
      {
        id: item.id,
        title: item.title,
        coverUrl: resolveCardImageUrl(item),
        badge: item.scrapePending ? t('3f02cd7cf4b80181') : undefined,
      },
    ]
  }),
)
</script>

<style scoped lang="less">
.resource-browser {
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.resource-browser__hint {
  margin: var(--sm-space-1) var(--sm-space-2) 0;
  font-size: 12px;
  color: var(--sm-color-text-muted);
}

.resource-browser__grid {
  flex: 1;
  min-height: 0;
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
