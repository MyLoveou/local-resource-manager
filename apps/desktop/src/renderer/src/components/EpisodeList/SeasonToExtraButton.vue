<script setup lang="ts">
import { ref } from 'vue'
import { NButton } from 'naive-ui'
import { t } from '@/i18n'
import EpisodeToExtraModal from './EpisodeToExtraModal.vue'
import type { SeriesSeason } from '@/domain'

const props = defineProps<{
  resourceId: number
  seasons: SeriesSeason[]
  seasonNumber: number
}>()
const emit = defineEmits<{ changed: [] }>()

const open = ref(false)
</script>

<template>
  <n-button size="tiny" @click="open = true">
    {{ t('batchToExtra' /* i18n: 批量转为特典 */) }}
  </n-button>
  <EpisodeToExtraModal
    v-model:show="open"
    :resource-id="resourceId"
    :seasons="seasons"
    :season-number="seasonNumber"
    @changed="emit('changed')"
  />
</template>
