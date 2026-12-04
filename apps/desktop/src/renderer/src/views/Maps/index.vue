<template>
  <SavedViewGrid
    kind="map"
    :cards="cards"
    :all-count="allCount"
    :loading="loading"
    @open="open"
    @create="editorOpen = true"
  />
  <TimelineEditorModal v-model:show="editorOpen" kind="map" @saved="refresh" />
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import SavedViewGrid from '@/components/SavedViewGrid/index.vue'
import TimelineEditorModal from '@/components/TimelineEditorModal/index.vue'
import {
  toSavedViewCard,
  useSavedViewCards,
  type SavedViewCard,
  type SavedViewCardsData,
} from '@/hooks/useSavedViewCards'
import { getPhotoTimeline, listSavedViews } from '@/infrastructure/http'
import { useLibraryStore } from '@/application/stores/library'
import type { SavedViewFilters, TimelineScope } from '@/domain'
import { photoViewScopeFor, savedPhotoViewScope } from '@/domain/capabilities'

const route = useRoute()
const router = useRouter()
const library = useLibraryStore()
const { cards, allCount, loading, load } = useSavedViewCards('map')
const editorOpen = ref(false)
const type = computed(() => photoViewScopeFor(route.params.type, 'map'))

function mapQuery(scope: TimelineScope, filters?: Partial<SavedViewFilters>) {
  return {
    scope,
    includeAll: true,
    imageRule: filters?.image,
    videoRule: filters?.video,
    tagIds: filters?.tagIds?.length ? filters.tagIds : undefined,
    characterIds: filters?.characterIds?.length ? filters.characterIds : undefined,
    personIds: filters?.personIds?.length ? filters.personIds : undefined,
    dateFrom: filters?.dateFrom,
    dateTo: filters?.dateTo,
    includeUntimed: true,
    mapVisible: true,
    mapOnly: true,
  } as const
}

async function loadCards(): Promise<SavedViewCardsData> {
  const routeType = route.params.type
  const [views, all] = await Promise.all([
    listSavedViews(undefined, 'map'),
    getPhotoTimeline(mapQuery(type.value ?? 'media')),
  ])
  const next: SavedViewCard[] = []
  for (const view of views) {
    const scope = savedPhotoViewScope(routeType, 'map', view.scope)
    if (!scope) continue
    const timeline = await getPhotoTimeline(mapQuery(scope, view.filters))
    next.push(toSavedViewCard(view, timeline))
  }
  return { allCount: all.total, cards: next }
}

function refresh(): void {
  void load(loadCards)
}

function open(id: string): void {
  void router.push(type.value ? `/library/${type.value}/maps/${id}` : `/maps/${id}`)
}

watch(type, refresh)
watch(
  () => [
    library.savedViewsRevision,
    library.resourceRevision('image') + library.resourceRevision('video'),
    library.watchRevision,
  ],
  refresh,
)
onMounted(refresh)
</script>
