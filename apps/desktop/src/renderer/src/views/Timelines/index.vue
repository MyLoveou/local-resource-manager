<template>
  <SavedViewGrid
    kind="timeline"
    :cards="cards"
    :all-count="allCount"
    :loading="loading"
    @open="open"
    @create="editorOpen = true"
  />
  <TimelineEditorModal v-model:show="editorOpen" @saved="refresh" />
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
import { photoViewScopeFor, savedPhotoViewScope } from '@/domain/capabilities'

const route = useRoute()
const router = useRouter()
const library = useLibraryStore()
const { cards, allCount, loading, load } = useSavedViewCards('timeline')
const editorOpen = ref(false)
const type = computed(() => photoViewScopeFor(route.params.type, 'timeline'))

async function loadCards(): Promise<SavedViewCardsData> {
  const routeType = route.params.type
  const [views, all] = await Promise.all([
    listSavedViews(),
    getPhotoTimeline({
      scope: type.value || 'media',
    }),
  ])
  const next: SavedViewCard[] = []
  for (const view of views) {
    const scope = savedPhotoViewScope(routeType, 'timeline', view.scope)
    if (!scope) continue
    const timeline = await getPhotoTimeline({
      scope,
      imageRule: view.filters.image,
      videoRule: view.filters.video,
      tagIds: view.filters.tagIds,
      dateFrom: view.filters.dateFrom,
      dateTo: view.filters.dateTo,
      includeUntimed: view.filters.includeUntimed,
    })
    next.push(toSavedViewCard(view, timeline))
  }
  return { allCount: all.total, cards: next }
}

function refresh(): void {
  void load(loadCards)
}

function open(id: string): void {
  void router.push(type.value ? `/library/${type.value}/timelines/${id}` : `/timelines/${id}`)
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
