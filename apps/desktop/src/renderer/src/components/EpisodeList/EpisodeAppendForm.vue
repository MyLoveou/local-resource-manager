<script setup lang="ts">
import { ref } from 'vue'
import { t } from '@/i18n'
import { appendEpisode } from '@/hooks/useEpisodeMaintenance'

const props = defineProps<{ resourceId: number; busy: boolean }>()
const emit = defineEmits<{ changed: [] }>()

const newSeason = ref(1)
const newEpisode = ref(1)
const adding = ref(false)

async function append(): Promise<void> {
  if (adding.value || props.busy) return
  adding.value = true
  try {
    if (await appendEpisode(props.resourceId, newSeason.value, newEpisode.value)) {
      newEpisode.value++
      emit('changed')
    }
  } finally {
    adding.value = false
  }
}
</script>

<template>
  <details>
    <summary>{{ t('appendSeriesEpisode' /* i18n: 追加剧集 */) }}</summary>
    <form @submit.prevent="append">
      <label
        >{{ t('assignmentSeason' /* i18n: 季号 */) }}
        <input v-model.number="newSeason" type="number" min="0" max="9999" required />
      </label>
      <label
        >{{ t('assignmentEpisode' /* i18n: 集号 */) }}
        <input v-model.number="newEpisode" type="number" min="0" max="9999" required />
      </label>
      <button :disabled="busy || adding">
        {{ t('chooseEpisodeVideo' /* i18n: 选择视频并追加 */) }}
      </button>
    </form>
  </details>
</template>
