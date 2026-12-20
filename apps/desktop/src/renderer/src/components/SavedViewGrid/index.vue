<template>
  <div class="saved-view">
    <div class="saved-view__head">
      <h2>{{ t(text.title) }}</h2>
      <n-button size="small" type="primary" @click="$emit('create')">
        {{ t(text.create) }}
      </n-button>
    </div>
    <p class="saved-view__hint">
      {{ t(text.hint) }}
    </p>
    <div v-if="loading" class="saved-view__empty">
      {{ emptyLabel }}
    </div>
    <div v-else class="saved-view__grid">
      <button
        type="button"
        class="saved-view__all"
        :style="{ background: allGradient }"
        @click="$emit('open', 'all')"
      >
        <span class="saved-view__all-title">{{ t(text.all) }}</span>
        <span class="saved-view__all-meta"
          >{{ allCount }} {{ t('itemsImagesVideos' /* i18n: 项 · 图片 + 视频 */) }}</span
        >
      </button>
      <CollectionCard
        v-for="card in cards"
        :key="card.id"
        :title="card.name"
        :member-count="card.count"
        :previews="card.previews"
        @open="$emit('open', String(card.id))"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
/** 时间线 / 地图规则列表的共用卡片网格（取数由视图负责） */
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed } from 'vue'
import { NButton } from 'naive-ui'
import CollectionCard from '@/components/CollectionCard/index.vue'
import type { SavedViewCard } from '@/hooks/useSavedViewCards'

/** 按 kind 分支的 i18n key 表 */
const TEXT = {
  timeline: {
    title: 'timeline' /* i18n: 时间线 */,
    hint: 'aTimelineIsAResourceView' /* i18n: 时间线是按规则自动聚合的资源视图，不复制资源。 */,
    create: 'newTimeline' /* i18n: 新建时间线 */,
    all: 'allMedia' /* i18n: 全部媒体 */,
    allGradient: 'linear-gradient(135deg, #1f2937, #4b5563)',
  },
  map: {
    title: 'map' /* i18n: 地图 */,
    hint: 'theMapIsAResourceView' /* i18n: 地图是按 GPS 自动聚合的资源视图，不复制资源；只有加入地图且带 GPS 的图片/视频会显示。 */,
    create: 'newMapRule' /* i18n: 新建地图规则 */,
    all: 'allMaps' /* i18n: 全部地图 */,
    allGradient: 'linear-gradient(135deg, #065f46, #0f766e)',
  },
} as const

const props = withDefaults(
  defineProps<{
    kind: 'timeline' | 'map'
    cards: SavedViewCard[]
    allCount: number
    loading?: boolean
    allGradient?: string
    emptyText?: string
  }>(),
  {
    loading: false,
    allGradient: '',
    emptyText: '',
  },
)

defineEmits<{
  open: [id: string]
  create: []
}>()

const text = computed(() => TEXT[props.kind])
const emptyLabel = computed(() => props.emptyText || t('loading' /* i18n: 加载中… */))
const allGradient = computed(() => props.allGradient || text.value.allGradient)
</script>

<style scoped lang="less">
.saved-view {
  height: 100%;
  overflow: auto;
  padding: 20px;
}

.saved-view__head {
  display: flex;
  align-items: center;
  justify-content: space-between;

  h2 {
    margin: 0;
    font-size: 18px;
  }
}

.saved-view__hint {
  margin: 8px 0 16px;
  color: var(--sm-color-text-muted);
  font-size: 12px;
}

.saved-view__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 12px;
}

.saved-view__all {
  aspect-ratio: 4 / 3;
  border: 1px solid var(--sm-color-border);
  border-radius: 12px;
  color: #fff;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  align-items: flex-start;
  padding: 14px;
  cursor: pointer;
  text-align: left;
}

.saved-view__all-title {
  font-size: 16px;
  font-weight: 600;
}

.saved-view__all-meta {
  margin-top: 4px;
  font-size: 12px;
  opacity: 0.75;
}

.saved-view__empty {
  padding: 20px;
  color: var(--sm-color-text-muted);
  font-size: 13px;
}
</style>
