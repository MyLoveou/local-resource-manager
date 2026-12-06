<script setup lang="ts">
import { computed, ref } from 'vue'
import { t } from '@/i18n'
import { NInput } from 'naive-ui'
import { formatDuration } from '@/domain/format'
import { notify } from '@/application/notify'
import { appendExtra } from '@/hooks/useEpisodeMaintenance'
import type { SeriesExtra } from '@/domain'
import ExtraEditModal from './ExtraEditModal.vue'

const props = defineProps<{
  resourceId?: number
  extras: SeriesExtra[]
  resolveUrl: (url: string) => string
}>()
const emit = defineEmits<{
  play: [fileId: number]
  refresh: []
}>()

const busy = ref(false)
const query = ref('')
const filtered = computed(() => {
  const value = query.value.trim().toLowerCase()
  if (!value) return props.extras
  return props.extras.filter((extra) => (extra.title || '').toLowerCase().includes(value))
})
const editOpen = ref(false)
const editing = ref<SeriesExtra | null>(null)

function openEdit(extra: SeriesExtra): void {
  editing.value = extra
  editOpen.value = true
}

async function addFile(): Promise<void> {
  if (busy.value || props.resourceId == null) return
  busy.value = true
  try {
    if (await appendExtra(props.resourceId)) {
      notify.toast.success(t('addExtraDone' /* i18n: 已添加特典 */))
      emit('refresh')
    }
  } catch {
    notify.toast.error(t('operationFailed' /* i18n: 操作失败 */))
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="episode-list__label">
    {{ t('specials' /* i18n: 特典 */) }}
    <button type="button" class="episode-list__action" :disabled="busy" @click="addFile">
      {{ t('addExtra' /* i18n: 添加特典 */) }}
    </button>
    <n-input
      v-model:value="query"
      size="tiny"
      class="episode-list__extra-filter"
      clearable
      :placeholder="t('filterExtras' /* i18n: 筛选特典 */)"
    />
  </div>
  <div v-if="filtered.length" class="episode-list__grid">
    <div v-for="extra in filtered" :key="extra.fileId" class="episode-card-wrap">
      <button type="button" class="episode-card" @click="emit('play', extra.fileId)">
        <img
          v-if="extra.coverUrl"
          class="episode-card__cover"
          :src="resolveUrl(extra.coverUrl)"
          alt=""
        />
        <div v-else class="episode-card__cover episode-card__cover--empty">
          {{ t('specials' /* i18n: 特典 */) }}
        </div>
        <div class="episode-card__meta">
          <span class="episode-card__title" :title="extra.title || t('specials' /* i18n: 特典 */)">
            {{ extra.title || t('specials' /* i18n: 特典 */) }}
          </span>
        </div>
        <span class="episode-card__duration">{{ formatDuration(extra.duration) }}</span>
      </button>
      <button
        type="button"
        class="episode-card__more"
        :title="t('editExtra' /* i18n: 编辑特典 */)"
        @click="openEdit(extra)"
      >
        ✎
      </button>
    </div>
  </div>
  <ExtraEditModal
    v-if="resourceId != null"
    v-model:show="editOpen"
    :resource-id="resourceId"
    :extra="editing"
    @changed="emit('refresh')"
  />
</template>
<style scoped>
.episode-list__extra-filter {
  width: 160px;
  margin-left: auto;
}
</style>
