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
import { ref } from 'vue'
import SavedViewGrid from '@/components/SavedViewGrid/index.vue'
import TimelineEditorModal from '@/components/TimelineEditorModal/index.vue'
import { useSavedViewList } from '@/hooks/useSavedViewList'

const { cards, allCount, loading, refresh, open } = useSavedViewList('map')
const editorOpen = ref(false)
</script>
