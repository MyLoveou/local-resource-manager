<template>
  <div class="season-panel">
    <p class="season-panel__summary">
      {{ summary }}
    </p>
    <div v-if="seasons.length > 1 || extrasCount" class="season-panel__tabs">
      <button
        v-for="item in seasons"
        :key="item.seasonNumber"
        type="button"
        :class="['season-panel__tab', { 'is-active': item.seasonNumber === season }]"
        @click="seasonNumber = item.seasonNumber"
      >
        {{ t('hardcodedCSeasonNumber' /* i18n: 第 {season} 季 */, { season: item.seasonNumber }) }}
        <span v-if="!isScraped(item)" class="season-panel__tab-badge">{{
          t('notScraped' /* i18n: 未刮 */)
        }}</span>
      </button>
      <button
        v-if="extrasCount"
        type="button"
        class="season-panel__tab"
        :class="{ 'is-active': extraTabActive }"
        @click="extraTabActive = !extraTabActive"
      >
        {{ t('specials' /* i18n: 特典 */) }} {{ extrasCount }}
      </button>
    </div>

    <p v-if="extraTabActive" class="season-panel__hint">
      {{
        t(
          'extrasAreNotScrapedSeparatelyView' /* i18n: 特典不单独刮削；在系列详情页可以逐条查看与播放。 */,
        )
      }}
    </p>

    <template v-if="current">
      <img
        v-if="coverSrc"
        class="season-panel__cover"
        :src="resolveLibraryMediaUrl(coverSrc)"
        alt=""
      />
      <div v-else class="season-panel__cover season-panel__cover--empty">
        {{ t('noCover' /* i18n: 无封面 */) }}
      </div>

      <p v-if="usingWorkCatalog" class="season-panel__hint">
        {{ t('thisSeasonHasNoProfileOf' /* i18n: 这一季还没有自己的档案，下面显示作品级资料。 */) }}
      </p>
      <dl class="season-panel__meta">
        <dt v-if="current.title">
          {{ t('season2' /* i18n: 季 */) }}
        </dt>
        <dd v-if="current.title">
          {{ current.title }}
        </dd>
        <dt v-if="nameCn">
          {{ t('chineseTitle' /* i18n: 中文名 */) }}
        </dt>
        <dd v-if="nameCn">
          {{ nameCn }}
        </dd>
        <dt v-if="catalog?.originalTitle">
          {{ t('originalTitle' /* i18n: 原名 */) }}
        </dt>
        <dd v-if="catalog?.originalTitle">
          {{ catalog.originalTitle }}
        </dd>
        <dt v-if="catalog?.date">
          {{ t('aired' /* i18n: 放送 */) }}
        </dt>
        <dd v-if="catalog?.date">
          {{ catalog.date }}
        </dd>
        <template v-if="showCatalogDetails">
          <dt v-if="catalog?.platform">
            {{ t('platform' /* i18n: 平台 */) }}
          </dt>
          <dd v-if="catalog?.platform">
            {{ catalog.platform }}
          </dd>
          <template v-for="row in infoboxRows" :key="row.key">
            <dt>{{ row.key }}</dt>
            <dd>{{ row.text }}</dd>
          </template>
        </template>
        <dt>{{ t('episodes' /* i18n: 集数 */) }}</dt>
        <dd>
          {{ siteEps }} {{ t('local' /* i18n: / 本地 */) }} {{ current.episodes?.length ?? 0 }}
        </dd>
        <dt v-if="catalog?.siteScore">
          {{ t('rating' /* i18n: 评分 */) }}
        </dt>
        <dd v-if="catalog?.siteScore">
          {{ catalog.siteScore.toFixed(1) }}
        </dd>
        <dt v-if="current.scrapedSource">
          {{ t('source' /* i18n: 来源 */) }}
        </dt>
        <dd v-if="current.scrapedSource">
          {{ current.scrapedSource }}
        </dd>
      </dl>

      <p v-if="synopsis" class="season-panel__synopsis">
        {{ synopsis }}
      </p>
      <p v-else class="season-panel__hint">
        {{ t('thisSeasonHasNoDescriptionYet' /* i18n: 这一季还没有简介。 */) }}
      </p>

      <button
        v-if="allowScrape"
        type="button"
        class="season-panel__action"
        @click="scrapeOpen = true"
      >
        {{ t('scrapeThisSeason' /* i18n: 刮削本季 */) }}
      </button>
      <div v-if="resourceId != null" class="season-panel__actions">
        <button type="button" class="season-panel__action" @click="openMaintenance('merge')">
          {{ t('mergeSeasons' /* i18n: 合并季 */) }}
        </button>
        <button type="button" class="season-panel__action" @click="openMaintenance('split')">
          {{ t('splitSeason' /* i18n: 拆分季 */) }}
        </button>
      </div>
    </template>
    <p v-else class="season-panel__hint">
      {{ t('thisWorkHasNoSeasonsYet' /* i18n: 这部作品还没有季。 */) }}
    </p>

    <SeasonScrape
      v-if="allowScrape && resourceId != null"
      v-model:show="scrapeOpen"
      :resource-id="resourceId"
      :season="seasonNumber"
      :season-title="current?.title ?? null"
      :fallback-title="fallbackTitle"
      @applied="emit('refresh')"
    />
    <SeasonMaintenanceModal
      v-if="resourceId != null"
      v-model:show="maintenanceOpen"
      :mode="maintenanceMode"
      :resource-id="resourceId"
      :season="seasonNumber"
      :seasons="seasons.map((item) => item.seasonNumber)"
      @changed="emit('refresh')"
    />
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, ref, watch } from 'vue'
import SeasonScrape from '@/components/SeasonScrape/index.vue'
import SeasonMaintenanceModal from '@/components/SeasonMaintenanceModal/index.vue'
import { resolveLibraryMediaUrl } from '@/infrastructure/http'
import { catalogInfoboxRows } from '@/domain/infoPanelFormat'
import type { SeriesSeason, WorkCatalog } from '@/domain'
const props = withDefaults(
  defineProps<{
    resourceId?: number
    allowScrape: boolean
    seasons: SeriesSeason[]
    /** 外部（详情页选中某一集）指定的季 */
    season: number
    fallbackTitle?: string | null
    /** 作品封面：季封面缺失时回退 */
    resourceCover?: string | null
    /** 作品级档案/简介：季还没有自己的档案时回退展示 */
    resourceCatalog?: WorkCatalog | null
    resourceSynopsis?: string | null
    /** 是否在季资料里展示平台/Infobox；AV 已有专用面板，避免重复 */
    showCatalogDetails?: boolean
    /** 特典作为最后一个标签 */
    extras?: {
      title?: string | null
      fileId: number
    }[]
  }>(),
  {
    resourceId: undefined,
    fallbackTitle: null,
    resourceCover: null,
    resourceCatalog: null,
    resourceSynopsis: null,
    showCatalogDetails: true,
    extras: () => [],
  },
)
const emit = defineEmits<{
  refresh: []
  'update:season': [number]
}>()
const seasonNumber = ref(props.season || props.seasons[0]?.seasonNumber || 1)
const scrapeOpen = ref(false)
const maintenanceOpen = ref(false)
const maintenanceMode = ref<'merge' | 'split'>('merge')
function openMaintenance(mode: 'merge' | 'split'): void {
  maintenanceMode.value = mode
  maintenanceOpen.value = true
}
watch(
  () => props.season,
  (next) => {
    if (next && next !== seasonNumber.value) seasonNumber.value = next
  },
)
watch(seasonNumber, (next) => emit('update:season', next))
watch(
  () => props.seasons.length,
  () => {
    if (!props.seasons.some((item) => item.seasonNumber === seasonNumber.value)) {
      seasonNumber.value = props.seasons[0]?.seasonNumber ?? 1
    }
  },
)
const extraTabActive = ref(false)
const extrasCount = computed(() => props.extras?.length ?? 0)
const totalEpisodes = computed(() =>
  props.seasons.reduce((sum, item) => sum + (item.episodes?.length ?? 0), 0),
)

/** 刮过的季：有来源、有档案或有封面；只看 catalog 会把「只刮了封面」当成未刮 */
function isScraped(item: SeriesSeason): boolean {
  return Boolean(item.scrapedSource || item.catalog || item.coverUrl)
}
const scrapedSeasons = computed(() => props.seasons.filter(isScraped).length)
const summary = computed(
  () =>
    t('name1SeasonsName2Episodes' /* i18n: {name1} 季 · {name2} 集 */, {
      name1: props.seasons.length,
      name2: totalEpisodes.value,
    }) +
    (scrapedSeasons.value
      ? t('name1SeasonsScraped' /* i18n: · 已刮 {name1} 季 */, {
          name1: scrapedSeasons.value,
        })
      : ''),
)
const coverSrc = computed(() => current.value?.coverUrl || props.resourceCover || null)
const current = computed(
  () => props.seasons.find((item) => item.seasonNumber === seasonNumber.value) ?? null,
)
const ownCatalog = computed(() => current.value?.catalog ?? null)
/** 季没有自己的档案时用作品级档案顶上（B 规则之外的老库也适用） */
const usingWorkCatalog = computed(() => !ownCatalog.value && Boolean(props.resourceCatalog))
const catalog = computed(() => ownCatalog.value ?? props.resourceCatalog ?? null)
const synopsis = computed(
  () => current.value?.synopsis ?? (usingWorkCatalog.value ? props.resourceSynopsis : null) ?? null,
)
const nameCn = computed(() => catalog.value?.nameCn ?? null)
const infoboxRows = computed(() => catalogInfoboxRows(catalog.value?.infobox))
const siteEps = computed(() => catalog.value?.eps ?? catalog.value?.totalEpisodes ?? '—')
</script>

<style scoped lang="less">
.season-panel__summary {
  margin: 0;
  font-size: 12px;
  color: var(--sm-color-text-muted, #6b7280);
}

.season-panel__tab-badge {
  margin-left: 4px;
  font-size: 10px;
  opacity: 0.7;
}

.season-panel {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.season-panel__tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.season-panel__tab {
  border: 1px solid var(--sm-color-border);
  background: transparent;
  border-radius: 999px;
  padding: 2px 10px;
  font-size: 12px;
  color: inherit;
  cursor: pointer;
}

.season-panel__tab.is-active {
  border-color: var(--sm-color-primary, #2080f0);
  color: var(--sm-color-primary, #2080f0);
}

.season-panel__cover {
  width: 100%;
  max-height: 180px;
  object-fit: cover;
  border-radius: 6px;
}

.season-panel__cover--empty {
  display: grid;
  place-items: center;
  height: 90px;
  font-size: 12px;
  color: var(--sm-color-text-muted, #9ca3af);
  background: var(--sm-color-bg-muted);
}

.season-panel__meta {
  display: grid;
  grid-template-columns: 46px 1fr;
  gap: 2px 8px;
  margin: 0;
  font-size: 12px;
}

.season-panel__meta dt {
  color: var(--sm-color-text-muted, #6b7280);
}

.season-panel__meta dd {
  margin: 0;
  word-break: break-all;
}

.season-panel__synopsis {
  margin: 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--sm-color-text-muted, #6b7280);
}

.season-panel__hint {
  margin: 0;
  font-size: 12px;
  color: var(--sm-color-text-muted, #9ca3af);
}

.season-panel__action {
  align-self: flex-start;
  border: 1px solid var(--sm-color-border);
  background: transparent;
  border-radius: 6px;
  padding: 4px 10px;
  font-size: 12px;
  color: inherit;
  cursor: pointer;
}
</style>
