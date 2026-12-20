<template>
  <n-modal
    class="sm-dialog--sm"
    :show="show"
    preset="card"
    :title="
      mode === 'merge' ? t('mergeSeasons' /* i18n: 合并季 */) : t('splitSeason' /* i18n: 拆分季 */)
    "
    @update:show="emit('update:show', $event)"
  >
    <p class="season-maintenance__hint">
      {{
        mode === 'merge'
          ? t(
              'mergeSeasonsHint' /* i18n: 把本季所有集移到目标季，原季会被删除；集号冲突时不会执行。 */,
            )
          : t('splitSeasonHint' /* i18n: 从指定集号起（含）移到目标季；目标季不存在时自动创建。 */)
      }}
    </p>
    <label class="season-maintenance__field">
      {{ t('targetSeason' /* i18n: 目标季 */) }}
      <n-input-number v-model:value="target" :min="0" :max="9999" />
    </label>
    <label v-if="mode === 'split'" class="season-maintenance__field">
      {{ t('fromEpisode' /* i18n: 从第几集起 */) }}
      <n-input-number v-model:value="fromEpisode" :min="0" :max="9999" />
    </label>
    <div class="season-maintenance__actions">
      <n-button @click="emit('update:show', false)">{{ t('cancel' /* i18n: 取消 */) }}</n-button>
      <n-button type="primary" :disabled="busy || target == null" @click="submit">
        {{ t('save' /* i18n: 保存 */) }}
      </n-button>
    </div>
  </n-modal>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { ref, watch } from 'vue'
import { NButton, NInputNumber, NModal } from 'naive-ui'
import { mergeSeasons, splitSeason } from '@/hooks/useEpisodeMaintenance'
import { notify } from '@/application/notify'

const props = defineProps<{
  show: boolean
  mode: 'merge' | 'split'
  resourceId: number
  season: number
  seasons: number[]
}>()
const emit = defineEmits<{
  'update:show': [boolean]
  changed: []
}>()
const busy = ref(false)
const target = ref<number | null>(null)
const fromEpisode = ref<number | null>(null)

watch(
  () => [props.show, props.mode, props.season] as const,
  ([show, mode, season]) => {
    if (!show) return
    target.value =
      mode === 'merge' ? (props.seasons.find((item) => item !== season) ?? null) : season + 1
    fromEpisode.value = 1
  },
  { immediate: true },
)

async function submit(): Promise<void> {
  if (target.value == null || busy.value) return
  busy.value = true
  try {
    if (props.mode === 'merge') {
      await mergeSeasons(props.resourceId, props.season, target.value)
    } else {
      await splitSeason(props.resourceId, props.season, fromEpisode.value ?? 0, target.value)
    }
    notify.toast.success(
      props.mode === 'merge'
        ? t('mergeSeasonsDone' /* i18n: 已合并 */)
        : t('splitSeasonDone' /* i18n: 已拆分 */),
    )
    emit('update:show', false)
    emit('changed')
  } catch (error) {
    notify.toast.error(String(error))
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.season-maintenance__hint {
  margin: 0 0 var(--sm-space-3);
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
  line-height: var(--sm-line-base);
}
.season-maintenance__field {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sm-space-2);
  margin-bottom: var(--sm-space-2);
  font-size: var(--sm-font-sm);
}
.season-maintenance__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--sm-space-2);
  margin-top: var(--sm-space-3);
}
</style>
