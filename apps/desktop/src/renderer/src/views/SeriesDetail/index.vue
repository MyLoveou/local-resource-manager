<template>
  <div class="series-detail">
    <header class="series-detail__head">
      <button type="button" class="series-detail__back" @click="goBack">
        {{ t('53981d59f2d6dd55') }}
      </button>
      <h1 class="series-detail__title">
        {{ resource?.title || t('069aa5c9b5a69ca9') }}
      </h1>
      <span v-if="counts" class="series-detail__counts">{{ counts }}</span>
    </header>

    <p v-if="error" class="series-detail__error">
      {{ error }}
      <button type="button" @click="load">
        {{ t('a1b7385e20997749') }}
      </button>
    </p>

    <div v-else-if="resource" class="series-detail__body">
      <aside class="series-detail__aside">
        <img v-if="coverSrc" class="series-detail__cover" :src="coverSrc" alt="" />
        <div v-else class="series-detail__cover series-detail__cover--empty">
          {{ t('709586a0fa427aa7') }}
        </div>
        <dl class="series-detail__meta">
          <dt v-if="resource.sourceName">
            {{ t('33e98190d02aad21') }}
          </dt>
          <dd v-if="resource.sourceName">
            {{ resource.sourceName }}
          </dd>
          <dt>{{ t('a455578786f455c7') }}</dt>
          <dd>{{ resource.type === 'av' ? 'AV' : t('62210526199b942e') }}</dd>
        </dl>
      </aside>

      <main class="series-detail__main">
        <EpisodeList
          v-if="resource.id != null"
          :resource-id="resource.id"
          :seasons="resource.seasons ?? []"
          :extras="resource.extras ?? []"
          allow-scrape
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
          {{ t('2e72a082d3b4a7b9') }}
        </p>
      </main>
      <SeasonScrape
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
import type { Resource } from '@/domain'
const route = useRoute()
const router = useRouter()
const selection = useSelectionStore()
const resource = ref<Resource | null>(null)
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
  return t('6dd9c3f2a8c4742e', {
    name1: seasons.length,
    name2: episodes,
    name3: extras,
  })
})
async function load(): Promise<void> {
  const id = Number(route.params.id)
  error.value = ''
  if (!Number.isFinite(id) || id <= 0) {
    error.value = t('a4201660ed3e8ae4')
    return
  }
  try {
    resource.value = await getResource(id)
  } catch {
    resource.value = null
    error.value = t('94e372e149fed4aa')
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
  background: var(--sm-color-bg-muted, #eee);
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
