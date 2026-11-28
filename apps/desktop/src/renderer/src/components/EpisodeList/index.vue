<template>
  <div class="episode-list">
    <div class="episode-list__bar">
      <span class="episode-list__hint">{{ summary }}</span>
      <button type="button" class="episode-list__action" :disabled="busy" @click="backfill">
        {{ t('f39574faacb1c393') }}
      </button>
    </div>

    <section v-for="season in seasons" :key="season.id ?? season.seasonNumber">
      <div class="episode-list__label">
        <img
          v-if="season.coverUrl"
          class="episode-list__season-cover"
          :src="resolveLibraryMediaUrl(season.coverUrl)"
          alt=""
          @click="$emit('seasonOpen', season.seasonNumber)"
        />
        {{ t('d1021b4e1b82c0c6') }} {{ season.seasonNumber }} 季
        <span v-if="season.title" class="episode-list__season-title">{{ season.title }}</span>
        <span v-if="seasonMeta(season)" class="episode-list__season-meta">
          {{ seasonMeta(season) }}
        </span>
        <button
          v-if="allowScrape"
          type="button"
          class="episode-list__action"
          :disabled="busy"
          @click="$emit('scrape', season.seasonNumber)"
        >
          {{ t('5045d6062a87f7ed') }}
        </button>
      </div>
      <div class="episode-list__grid">
        <div v-for="ep in season.episodes ?? []" :key="ep.fileId" class="episode-card-wrap">
          <button
            type="button"
            class="episode-card"
            :class="{ 'episode-card--selected': selectedFileId === ep.fileId }"
            @click="
              selectable
                ? $emit('select', season.seasonNumber, ep.fileId)
                : $emit('play', ep.fileId)
            "
          >
            <img
              v-if="ep.coverUrl"
              class="episode-card__cover"
              :src="resolveLibraryMediaUrl(ep.coverUrl)"
              alt=""
            />
            <div v-else class="episode-card__cover episode-card__cover--empty">EP</div>
            <div class="episode-card__meta">
              <span class="episode-card__no">{{ pad(ep.episodeNumber) }}</span>
              <span
                v-if="ep.hasSubtitles"
                class="episode-card__sub"
                :title="t('a1a8d3c5e9e5b6f6')"
                >{{ t('398e2cc4c083d306') }}</span
              >
            </div>
            <span v-if="ep.title" class="episode-card__ep-title" :title="ep.title">
              {{ ep.title }}
            </span>
            <span class="episode-card__duration">{{ durationLabel(ep.duration) }}</span>
          </button>
          <n-dropdown
            v-if="resourceId != null"
            trigger="click"
            size="small"
            :options="cardOptions"
            @select="(key: string) => onAction(ep, key)"
          >
            <button
              type="button"
              class="episode-card__more"
              :disabled="busy"
              :title="t('87b8eee8218289a1')"
            >
              ⋯
            </button>
          </n-dropdown>
        </div>
      </div>
    </section>

    <template v-if="extras.length">
      <div class="episode-list__label">
        {{ t('aa9f3194aea5872f') }}
      </div>
      <div class="episode-list__grid">
        <div v-for="extra in extras" :key="extra.fileId" class="episode-card-wrap">
          <button type="button" class="episode-card" @click="$emit('play', extra.fileId)">
            <img
              v-if="extra.coverUrl"
              class="episode-card__cover"
              :src="resolveLibraryMediaUrl(extra.coverUrl)"
              alt=""
            />
            <div v-else class="episode-card__cover episode-card__cover--empty">
              {{ t('aa9f3194aea5872f') }}
            </div>
            <div class="episode-card__meta">
              <span class="episode-card__title" :title="extra.title || t('aa9f3194aea5872f')">
                {{ extra.title || t('aa9f3194aea5872f') }}
              </span>
            </div>
            <span class="episode-card__duration">{{ durationLabel(extra.duration) }}</span>
          </button>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, ref } from 'vue'
import { NDropdown } from 'naive-ui'
import {
  attachSubtitle,
  backfillCovers,
  updateEpisodeCover,
} from '@/infrastructure/http/seriesAssets'
import { resolveLibraryMediaUrl } from '@/infrastructure/http'
import { notify } from '@/application/notify'
import type { SeriesEpisode, SeriesExtra, SeriesSeason } from '@/domain'
const props = defineProps<{
  resourceId?: number
  seasons: SeriesSeason[]
  extras: SeriesExtra[]
  /** 允许按季刮削（详情页才有） */
  allowScrape?: boolean
  /** 详情页才展示季的站点档案 */
  showSeasonMeta?: boolean
  /** 选中模式：点集先选中（详情页），而不是直接播放 */
  selectable?: boolean
  selectedFileId?: number | null
}>()
const emit = defineEmits<{
  scrape: [seasonNumber: number]
  select: [seasonNumber: number, fileId: number]
  seasonOpen: [seasonNumber: number]
  play: [fileId: number]
  refresh: []
}>()
const IMAGE_FILTER = {
  name: t('4b495f516f31bf40'),
  extensions: ['jpg', 'jpeg', 'png', 'webp'],
}
const SUBTITLE_FILTER = {
  name: t('398e2cc4c083d306'),
  extensions: ['srt', 'vtt', 'ass', 'ssa'],
}
const cardOptions = [
  {
    label: t('fc149410774de7cc'),
    key: 'cover',
  },
  {
    label: t('b40c57672bab3e83'),
    key: 'clear',
  },
  {
    label: t('80909d91eb96db05'),
    key: 'subtitle',
  },
]
const busy = ref(false)
const episodes = computed(() => props.seasons.flatMap((season) => season.episodes ?? []))
const withCover = computed(() => episodes.value.filter((ep: SeriesEpisode) => ep.hasCover).length)
const withSubs = computed(
  () => episodes.value.filter((ep: SeriesEpisode) => ep.hasSubtitles).length,
)
const summary = computed(() => {
  const total = episodes.value.length
  if (!total) return t('dc65be1beec9e797')
  return t('e07432ebbd266942', {
    name1: total,
    name2: withCover.value,
    name3: withSubs.value,
  })
})

/** 季的站点档案摘要：原名 · 集数 · 放送 · 评分 */
function seasonMeta(season: SeriesSeason): string {
  const catalog = season.catalog
  if (!catalog) return ''
  const parts: string[] = []
  const name = catalog.nameCn || catalog.originalTitle
  if (name) parts.push(name)
  const eps = catalog.eps ?? catalog.totalEpisodes
  if (eps)
    parts.push(
      t('e8e0a774ab197ae5', {
        name1: eps,
      }),
    )
  if (catalog.date) parts.push(catalog.date)
  if (catalog.siteScore)
    parts.push(
      t('968bfdb630e37416', {
        name1: catalog.siteScore.toFixed(1),
      }),
    )
  return parts.join(' · ')
}
function pad(value: number): string {
  return String(value).padStart(2, '0')
}

/** 时长：不足一小时用 mm:ss，超过用 h:mm:ss；未知返回空串 */
function durationLabel(seconds?: number | null): string {
  if (!seconds || !Number.isFinite(seconds) || seconds <= 0) return ''
  const total = Math.round(seconds)
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const rest = total % 60
  if (hours > 0) return `${hours}:${pad(minutes)}:${pad(rest)}`
  return `${minutes}:${pad(rest)}`
}
async function onAction(ep: SeriesEpisode, key: string): Promise<void> {
  if (props.resourceId == null || ep.id == null || busy.value) return
  busy.value = true
  try {
    if (key === 'cover') {
      const paths = (await window.electron.selectFiles([IMAGE_FILTER])) ?? []
      if (!paths[0]) return
      await updateEpisodeCover(ep.id, {
        imagePath: paths[0],
      })
      notify.toast.success(t('9f2bcb9c67b9092e'))
    } else if (key === 'clear') {
      await updateEpisodeCover(ep.id, {
        clear: true,
      })
      notify.toast.success(t('1accf900b6604308'))
    } else if (key === 'subtitle') {
      const paths = (await window.electron.selectFiles([SUBTITLE_FILTER])) ?? []
      if (!paths[0]) return
      await attachSubtitle(props.resourceId, paths[0], ep.id)
      notify.toast.success(t('e59bf9643ed4d9a1'))
    }
    emit('refresh')
  } catch {
    notify.toast.error(t('3762d7f1dfbdf6ef'))
  } finally {
    busy.value = false
  }
}
async function backfill(): Promise<void> {
  if (props.resourceId == null || busy.value) return
  busy.value = true
  try {
    const result = await backfillCovers(props.resourceId)
    if (result.generated === 0 && result.failed === 0) {
      notify.toast.info(t('63acdd2cfceb762c'))
    } else {
      notify.toast.success(
        t('b36f2b88c2b25e42', {
          name1: result.generated,
          name2: result.failed,
        }),
      )
    }
    emit('refresh')
  } catch {
    notify.toast.error(t('ace5e71a61dc8516'))
  } finally {
    busy.value = false
  }
}
</script>

<style scoped lang="less">
.episode-list__season-title {
  margin-left: 8px;
  font-size: 12px;
  color: var(--sm-color-text-muted, #6b7280);
}

.episode-list__season-meta {
  margin-left: 8px;
  font-size: 12px;
  font-weight: 400;
  color: var(--sm-color-text-muted, #6b7280);
}

.episode-list__season-synopsis {
  display: -webkit-box;
  margin: 4px 0 8px;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  font-size: 12px;
  color: var(--sm-color-text-muted, #6b7280);
}

.episode-list__season-cover {
  width: 28px;
  height: 40px;
  margin-right: 8px;
  border-radius: 3px;
  object-fit: cover;
  cursor: pointer;
  vertical-align: middle;
}

.episode-card--selected {
  outline: 2px solid var(--sm-color-primary, #2080f0);
  outline-offset: 1px;
}

.episode-list__bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
}

.episode-list__hint {
  font-size: 12px;
  color: var(--sm-color-text-muted, #6b7280);
}

.episode-list__action {
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 4px;
  border: 1px solid var(--sm-color-border);
  background: var(--sm-color-bg-surface);
  color: inherit;
  cursor: pointer;
}

.episode-list__label {
  font-size: 12px;
  color: var(--sm-color-text-muted, #6b7280);
  margin: 8px 0 4px;
}

.episode-list__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(84px, 1fr));
  gap: 6px;
}

.episode-card-wrap {
  position: relative;
}

.episode-card {
  position: relative;
}

.episode-card__duration {
  position: absolute;
  right: 4px;
  bottom: 2px;
  padding: 0 3px;
  border-radius: 3px;
  background: rgb(0 0 0 / 45%);
  color: #fff;
  font-size: 10px;
}

.episode-card--extra .episode-card__duration {
  position: static;
  margin-left: 6px;
  background: transparent;
  color: var(--sm-color-text-muted, #6b7280);
}
.episode-card {
  display: flex;
  flex-direction: column;
  gap: 2px;
  width: 100%;
  padding: 0;
  border: 1px solid var(--sm-color-border);
  border-radius: 6px;
  background: var(--sm-color-bg-surface);
  color: inherit;
  cursor: pointer;
  overflow: hidden;
}

.episode-card__cover {
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  background: var(--sm-color-bg-muted, #eee);
}

.episode-card__cover--empty {
  display: grid;
  place-items: center;
  font-size: 11px;
  color: var(--sm-color-text-muted, #9ca3af);
}

.episode-card__ep-title {
  overflow: hidden;
  max-width: 100%;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 11px;
  color: var(--sm-color-text-muted, #6b7280);
}
.episode-card__title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}
.episode-card__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 2px 4px;
  font-size: 11px;
}

.episode-card__sub {
  color: var(--sm-color-primary, #2f6fed);
}

.episode-card__more {
  position: absolute;
  top: 2px;
  right: 2px;
  width: 18px;
  height: 18px;
  border: none;
  border-radius: 4px;
  background: rgb(0 0 0 / 45%);
  color: #fff;
  font-size: 12px;
  line-height: 1;
  cursor: pointer;
}

.episode-list__extras {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.episode-card--extra {
  flex-direction: row;
  padding: 4px 8px;
  font-size: 11px;
}
</style>
