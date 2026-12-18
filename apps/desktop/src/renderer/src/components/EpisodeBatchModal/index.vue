<template>
  <n-modal
    v-model:show="show"
    class="sm-dialog--md"
    preset="card"
    :title="t('episodeBatchEdit' /* i18n: 批量调整集号 */)"
    :mask-closable="!busy"
  >
    <div class="batch">
      <p class="batch__hint">
        {{ t('episodeBatchHint' /* i18n: 修改季/集号后统一保存；目标槽位冲突会整体拒绝。 */) }}
      </p>
      <div class="batch__list">
        <div v-for="row in rows" :key="row.id" class="batch__row">
          <span class="batch__title" :title="row.title">{{ row.title }}</span>
          <n-input-number
            v-model:value="row.season"
            class="batch__num"
            size="small"
            :min="0"
            :max="9999"
            :disabled="busy"
          >
            <template #prefix>{{ t('seasonShort' /* i18n: 季 */) }}</template>
          </n-input-number>
          <n-input-number
            v-model:value="row.episode"
            class="batch__num"
            size="small"
            :min="0"
            :max="9999"
            :disabled="busy"
          >
            <template #prefix>{{ t('episodeShort' /* i18n: 集 */) }}</template>
          </n-input-number>
        </div>
      </div>
    </div>
    <template #footer>
      <div class="batch__footer">
        <n-button :disabled="busy" @click="show = false">{{
          t('cancel' /* i18n: 取消 */)
        }}</n-button>
        <n-button type="primary" :loading="busy" @click="onSave">{{
          t('save' /* i18n: 保存 */)
        }}</n-button>
      </div>
    </template>
  </n-modal>
</template>

<script setup lang="ts">
/** 批量调整一部作品各集的季/集号；只提交有变化的行。 */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInputNumber, NModal } from 'naive-ui'
import { notify } from '@/application/notify'
import { updateEpisodeBatch } from '@/hooks/useEpisodeMaintenance'
import type { SeriesSeason } from '@/domain'

interface Row {
  id: number
  title: string
  season: number
  episode: number
  originSeason: number
  originEpisode: number
}

const props = defineProps<{
  resourceId: number
  seasons: SeriesSeason[]
}>()
const emit = defineEmits<{ changed: [] }>()
const { t } = useI18n()
const show = defineModel<boolean>('show', { default: false })
const rows = ref<Row[]>([])
const busy = ref(false)

const initialRows = computed<Row[]>(() =>
  props.seasons.flatMap((season) =>
    (season.episodes ?? [])
      .filter((ep) => ep.id != null)
      .map((ep) => ({
        id: ep.id as number,
        title:
          ep.title ||
          `S${String(season.seasonNumber).padStart(2, '0')}E${String(ep.episodeNumber).padStart(2, '0')}`,
        season: season.seasonNumber,
        episode: ep.episodeNumber,
        originSeason: season.seasonNumber,
        originEpisode: ep.episodeNumber,
      })),
  ),
)

watch(show, (open) => {
  if (!open) return
  rows.value = initialRows.value
})

async function onSave(): Promise<void> {
  const items = rows.value
    .filter((row) => row.season !== row.originSeason || row.episode !== row.originEpisode)
    .map((row) => ({ id: row.id, season: row.season, episode: row.episode }))
  if (!items.length) {
    notify.toast.info(t('noChangesToSave' /* i18n: 没有要保存的更改 */))
    return
  }
  busy.value = true
  try {
    await updateEpisodeBatch(props.resourceId, items)
    notify.toast.success(
      t('episodeBatchDone' /* i18n: 已更新 {count} 集 */, { count: items.length }),
    )
    show.value = false
    emit('changed')
  } catch (error) {
    notify.fromError(error, { context: t('episodeBatchEdit' /* i18n: 批量调整集号 */) })
  } finally {
    busy.value = false
  }
}
</script>

<style scoped lang="less">
.batch {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.batch__hint {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}

.batch__list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 52vh;
  overflow: auto;
}

.batch__row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 0;
}

.batch__title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: var(--sm-font-sm);
}

.batch__num {
  width: 130px;
  flex-shrink: 0;
}

.batch__footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
</style>
