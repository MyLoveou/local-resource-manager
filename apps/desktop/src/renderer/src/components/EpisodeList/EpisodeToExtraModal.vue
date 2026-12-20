<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { NButton, NCheckbox, NModal } from 'naive-ui'
import { t } from '@/i18n'
import { notify } from '@/application/notify'
import { moveEpisodesToExtra } from '@/hooks/useEpisodeMaintenance'
import type { SeriesSeason } from '@/domain'

const props = defineProps<{
  show: boolean
  resourceId: number
  seasons: SeriesSeason[]
  seasonNumber: number
}>()
const emit = defineEmits<{
  'update:show': [value: boolean]
  changed: []
}>()

const selected = ref<number[]>([])
const busy = ref(false)
const season = computed(() =>
  props.seasons.find((item) => item.seasonNumber === props.seasonNumber),
)
const episodes = computed(() => season.value?.episodes ?? [])

watch(
  () => [props.show, props.seasonNumber],
  () => {
    selected.value = []
  },
)

function toggle(id: number, checked: boolean): void {
  selected.value = checked ? [...selected.value, id] : selected.value.filter((item) => item !== id)
}

async function submit(): Promise<void> {
  if (!selected.value.length || busy.value) return
  busy.value = true
  try {
    await moveEpisodesToExtra(props.resourceId, selected.value)
    notify.toast.success(t('movedToExtra' /* i18n: 已转为特典 */))
    emit('update:show', false)
    emit('changed')
  } catch {
    notify.toast.error(t('operationFailed' /* i18n: 操作失败 */))
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <n-modal
    class="sm-dialog--sm"
    :show="show"
    preset="card"
    :title="t('batchToExtra' /* i18n: 批量转为特典 */)"
    @update:show="emit('update:show', $event)"
  >
    <div class="to-extra">
      <div v-for="ep in episodes" :key="ep.id" class="to-extra__row">
        <n-checkbox
          :checked="selected.includes(ep.id ?? 0)"
          @update:checked="(checked: boolean) => toggle(ep.id ?? 0, checked)"
        />
        <span>{{
          t('hardcodedCSeasonNumber' /* i18n: 第 {season} 季 */, { season: seasonNumber })
        }}</span>
        <span class="to-extra__no">EP {{ ep.episodeNumber }}</span>
        <span class="to-extra__title">{{ ep.title }}</span>
      </div>
      <p v-if="!episodes.length" class="to-extra__empty">
        {{ t('emptyEpisodes' /* i18n: 本季暂无剧集 */) }}
      </p>
      <n-button type="primary" :disabled="!selected.length" :loading="busy" @click="submit">
        {{ t('batchToExtra' /* i18n: 批量转为特典 */) }} ({{ selected.length }})
      </n-button>
    </div>
  </n-modal>
</template>

<style scoped lang="less">
.to-extra {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 420px;
  overflow: auto;
}
.to-extra__row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.to-extra__no {
  color: var(--sm-color-text-muted);
}
.to-extra__title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.to-extra__empty {
  color: var(--sm-color-text-muted);
}
</style>
