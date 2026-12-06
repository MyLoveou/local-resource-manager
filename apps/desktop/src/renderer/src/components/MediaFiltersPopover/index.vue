<template>
  <n-popover trigger="click" placement="bottom-start" :width="520">
    <template #trigger>
      <n-badge :value="activeCount" :show="activeCount > 0" :max="99">
        <n-button size="small" :type="activeCount > 0 ? 'primary' : 'default'" ghost>
          {{ t('advancedFilters' /* i18n: 高级筛选 */) }}
        </n-button>
      </n-badge>
    </template>
    <div class="media-filters">
      <div class="media-filters__grid">
        <label v-for="field in textFields" :key="field.key" class="media-filters__field">
          <span>{{ field.label }}</span>
          <n-input
            size="small"
            clearable
            :value="props.media[field.key]"
            :placeholder="field.placeholder"
            @update:value="(value: string) => update(field.key, value)"
          />
        </label>
        <label v-for="field in numberFields" :key="field.key" class="media-filters__field">
          <span>{{ field.label }}</span>
          <n-input
            size="small"
            clearable
            :value="props.media[field.key]"
            :placeholder="field.placeholder"
            @update:value="(value: string) => update(field.key, value)"
          />
        </label>
      </div>
      <div class="media-filters__footer">
        <n-button size="small" quaternary :disabled="activeCount === 0" @click="reset">
          {{ t('resetFilters' /* i18n: 重置筛选 */) }}
        </n-button>
      </div>
    </div>
  </n-popover>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { NBadge, NButton, NInput, NPopover } from 'naive-ui'
import { emptyMediaFilter, countActiveMediaFilters, type MediaFilter } from '@/domain'

const { t } = useI18n()

const props = defineProps<{ media: MediaFilter }>()
const emit = defineEmits<{ 'update:media': [value: MediaFilter] }>()

type TextKey = 'codec' | 'audioCodec' | 'audioLanguage'
type NumberKey =
  | 'minWidth'
  | 'maxWidth'
  | 'minHeight'
  | 'maxHeight'
  | 'minDuration'
  | 'maxDuration'
  | 'minBitrate'
  | 'maxBitrate'
  | 'minFps'
  | 'maxFps'

const textFields: { key: TextKey; label: string; placeholder: string }[] = [
  { key: 'codec', label: t('mediaFilterCodec' /* i18n: 编码 */), placeholder: 'h264 / hevc' },
  {
    key: 'audioCodec',
    label: t('mediaFilterAudioCodec' /* i18n: 音轨编码 */),
    placeholder: 'aac / flac',
  },
  {
    key: 'audioLanguage',
    label: t('mediaFilterAudioLanguage' /* i18n: 音轨语言 */),
    placeholder: 'jpn / eng',
  },
]

const numberFields: { key: NumberKey; label: string; placeholder: string }[] = [
  { key: 'minWidth', label: t('mediaFilterMinWidth' /* i18n: 最小宽度 */), placeholder: 'px' },
  { key: 'maxWidth', label: t('mediaFilterMaxWidth' /* i18n: 最大宽度 */), placeholder: 'px' },
  { key: 'minHeight', label: t('mediaFilterMinHeight' /* i18n: 最小高度 */), placeholder: 'px' },
  { key: 'maxHeight', label: t('mediaFilterMaxHeight' /* i18n: 最大高度 */), placeholder: 'px' },
  {
    key: 'minDuration',
    label: t('mediaFilterMinDuration' /* i18n: 最短时长 */),
    placeholder: t('mediaFilterMinutesPlaceholder' /* i18n: 分钟 */),
  },
  {
    key: 'maxDuration',
    label: t('mediaFilterMaxDuration' /* i18n: 最长时长 */),
    placeholder: t('mediaFilterMinutesPlaceholder' /* i18n: 分钟 */),
  },
  {
    key: 'minBitrate',
    label: t('mediaFilterMinBitrate' /* i18n: 最低码率 */),
    placeholder: t('mediaFilterMbpsPlaceholder' /* i18n: Mbps */),
  },
  {
    key: 'maxBitrate',
    label: t('mediaFilterMaxBitrate' /* i18n: 最高码率 */),
    placeholder: t('mediaFilterMbpsPlaceholder' /* i18n: Mbps */),
  },
  { key: 'minFps', label: t('mediaFilterMinFps' /* i18n: 最低帧率 */), placeholder: 'fps' },
  { key: 'maxFps', label: t('mediaFilterMaxFps' /* i18n: 最高帧率 */), placeholder: 'fps' },
]

const activeCount = computed(() => countActiveMediaFilters(props.media))

function update(key: keyof MediaFilter, value: string): void {
  emit('update:media', { ...props.media, [key]: value })
}

function reset(): void {
  emit('update:media', emptyMediaFilter())
}
</script>

<style scoped lang="less">
.media-filters__grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--sm-space-2) var(--sm-space-3);
}

.media-filters__field {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}

.media-filters__footer {
  display: flex;
  justify-content: flex-end;
  margin-top: var(--sm-space-2);
}
</style>
