<template>
  <div class="series-detail">
    <header class="series-detail__head">
      <button type="button" class="series-detail__back" @click="goBack">
        {{ t('back3' /* i18n: ← 返回 */) }}
      </button>
      <h1 class="series-detail__title">
        {{ resource?.title || t('loading' /* i18n: 加载中… */) }}
      </h1>
      <span v-if="counts" class="series-detail__counts">{{ counts }}</span>
    </header>

    <p v-if="error" class="series-detail__error">
      {{ error }}
      <button type="button" @click="load">
        {{ t('retry' /* i18n: 重试 */) }}
      </button>
    </p>

    <div v-else-if="resource" class="series-detail__body">
      <aside class="series-detail__aside">
        <img v-if="coverSrc" class="series-detail__cover" :src="coverSrc" alt="" />
        <div v-else class="series-detail__cover series-detail__cover--empty">
          {{ t('noCover' /* i18n: 无封面 */) }}
        </div>
        <dl class="series-detail__meta">
          <dt v-if="resource.sourceName">
            {{ t('originalName' /* i18n: 原始名 */) }}
          </dt>
          <dd v-if="resource.sourceName">
            {{ resource.sourceName }}
          </dd>
          <dt>{{ t('type' /* i18n: 类型 */) }}</dt>
          <dd>{{ RESOURCE_TYPE_LABEL[resource.type] }}</dd>
        </dl>
      </aside>

      <main class="series-detail__main">
        <EpisodeList
          v-if="resource.id != null"
          :resource-id="resource.id"
          :seasons="resource.seasons ?? []"
          :extras="resource.extras ?? []"
          :allow-scrape="canScrapeSeason"
          show-season-meta
          selectable
          :selected-file-id="selectedFileId"
          @play="playEpisode"
          @scrape="openSeasonScrape"
          @select="onSelectEpisode"
          @season-open="openSeasonPanel"
          @refresh="load"
        />
        <p v-if="!hasEpisodes" class="series-detail__hint">
          {{
            t(
              'thisWorkHasNoEpisodeData' /* i18n: 该作品还没有集数据。可以回到库中重新导入，或先用「补封面」生成封面。 */,
            )
          }}
        </p>
      </main>
      <SeasonScrape
        v-if="canScrapeSeason"
        v-model:show="scrapeOpen"
        :resource-id="resource.id ?? 0"
        :season="scrapeSeason"
        :season-title="scrapeSeasonTitle"
        :fallback-title="resource?.title ?? null"
        @applied="load"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import EpisodeList from '@/components/EpisodeList/index.vue'
import SeasonScrape from '@/components/SeasonScrape/index.vue'
import { getResource, resolveLibraryMediaUrl } from '@/infrastructure/http'
import { openResource } from '@/infrastructure/consume/consumeResource'
import { useSelectionStore } from '@/application/stores/selection'
import {
  RESOURCE_TYPE_LABEL,
  canScrapeResourceType,
  isSeriesResourceType,
  type Resource,
} from '@/domain'
const route = useRoute()
const router = useRouter()
const selection = useSelectionStore()
const resource = ref<Resource | null>(null)
const canScrapeSeason = computed(() => {
  const type = resource.value?.type
  return type !== undefined && isSeriesResourceType(type) && canScrapeResourceType(type)
})
const error = ref('')
const scrapeOpen = ref(false)
const scrapeSeason = ref(1)
const scrapeSeasonTitle = computed(() => {
  const season = (resource.value?.seasons ?? []).find(
    (item) => item.seasonNumber === scrapeSeason.value,
  )
  return season?.title ?? null
})
const selectedFileId = ref<number | null>(null)

/** 点集：选中该集并让信息栏显示对应季；再点同一集才播放 */
function onSelectEpisode(seasonNumber: number, fileId: number): void {
  if (selectedFileId.value === fileId) {
    void playEpisode(fileId)
    return
  }
  selectedFileId.value = fileId
  if (resource.value?.id != null) selection.select(resource.value.id)
  selection.selectSeason(seasonNumber)
}
function openSeasonPanel(seasonNumber: number): void {
  if (resource.value?.id != null) selection.select(resource.value.id)
  selection.selectSeason(seasonNumber)
}
function openSeasonScrape(seasonNumber: number): void {
  if (!canScrapeSeason.value) return
  scrapeSeason.value = seasonNumber
  scrapeOpen.value = true
}
const coverSrc = computed(() => {
  const row = resource.value
  if (!row) return ''
  const raw = row.coverUrl || row.thumbnailPath
  return raw ? resolveLibraryMediaUrl(raw) : ''
})
const episodeFileIds = computed(() =>
  (resource.value?.seasons ?? []).flatMap((season) =>
    (season.episodes ?? []).map((episode) => episode.fileId),
  ),
)
const hasEpisodes = computed(() => episodeFileIds.value.length > 0)
const counts = computed(() => {
  if (!resource.value) return ''
  const seasons = resource.value.seasons ?? []
  const episodes = episodeFileIds.value.length
  const extras = (resource.value.extras ?? []).length
  if (!seasons.length && !extras) return ''
  return t(
    'seasonName1Name2EpisodesName3Extras' /* i18n: {name1} 季 · {name2} 集 · {name3} 特典 */,
    {
      name1: seasons.length,
      name2: episodes,
      name3: extras,
    },
  )
})
async function load(): Promise<void> {
  const id = Number(route.params.id)
  error.value = ''
  if (!Number.isFinite(id) || id <= 0) {
    error.value = t('workNotFound' /* i18n: 作品不存在 */)
    return
  }
  try {
    resource.value = await getResource(id)
  } catch {
    resource.value = null
    error.value = t('workNotFoundOrFailedTo' /* i18n: 作品不存在或加载失败 */)
  }
}
async function playEpisode(fileId: number): Promise<void> {
  const row = resource.value
  if (!row) return
  await openResource(row, {
    playlist: episodeFileIds.value,
    fileId,
  })
}
function goBack(): void {
  if (window.history.length > 1) router.back()
  else void router.push('/library/anime')
}
function onKey(event: KeyboardEvent): void {
  if (event.key === 'Escape') goBack()
}
watch(() => route.params.id, load, {
  immediate: true,
})
onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>

<style scoped lang="less">
.series-detail__head {
  display: flex;
  align-items: center;
  gap: 12px;
}

.series-detail__back {
  border: 1px solid var(--sm-color-border);
  background: var(--sm-color-bg-surface);
  color: inherit;
  border-radius: 6px;
  padding: 4px 10px;
  cursor: pointer;
}

.series-detail__title {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
}

.series-detail__counts {
  font-size: 12px;
  color: var(--sm-color-text-muted, #6b7280);
}

.series-detail__body {
  display: flex;
  gap: 16px;
  min-height: 0;
}

.series-detail__aside {
  width: 200px;
  flex-shrink: 0;
}

.series-detail__cover {
  width: 100%;
  aspect-ratio: 3 / 4;
  object-fit: cover;
  border-radius: 8px;
  background: var(--sm-color-bg-muted);
}

.series-detail__cover--empty {
  display: grid;
  place-items: center;
  font-size: 12px;
  color: var(--sm-color-text-muted, #9ca3af);
}

.series-detail__meta {
  margin: 10px 0 0;
  font-size: 12px;
}

.series-detail__meta dt {
  color: var(--sm-color-text-muted, #6b7280);
  margin-top: 6px;
}

.series-detail__meta dd {
  margin: 2px 0 0;
  word-break: break-all;
}

.series-detail__main {
  flex: 1;
  min-width: 0;
}

.series-detail__hint,
.series-detail__error {
  font-size: 13px;
  color: var(--sm-color-text-muted, #6b7280);
}
</style>
