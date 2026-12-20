<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { NButton, NSpin } from 'naive-ui'
import { Icon } from '@iconify/vue'
import AudioScrapePanel from '@/components/AudioScrapePanel/index.vue'
import AudioTrackScrapeModal from '@/components/AudioTrackScrapeModal/index.vue'
import { useAudioAlbumDetail } from '@/hooks/useAudioLibrary'
import { useAudioPlayback } from '@/hooks/useAudioPlayback'
import { audioImageSrc, useAudioImageAssets } from '@/hooks/useAudioImageAssets'
import {
  audioArtistNames,
  audioCreditName,
  audioTrackPosition,
  compareAudioTracks,
  formatAudioDuration,
  type AudioAlbumDetail,
  type AudioAlbumTrack,
} from '@/domain/audioOrganization'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { album, loading, error, load, replace } = useAudioAlbumDetail()
const { activeResourceId, play } = useAudioPlayback()
const {
  busy: imageBusy,
  error: imageError,
  chooseAlbumCover,
  removeAlbumCover,
} = useAudioImageAssets()
const trackScrapeOpen = ref(false)
const scrapeTrack = ref<AudioAlbumTrack | null>(null)
const albumId = computed(() => Number(route.params.id))
const tracks = computed(() => [...(album.value?.tracks ?? [])].sort(compareAudioTracks))
const playlistIds = computed(() => tracks.value.map((track) => track.resourceId))

watch(
  albumId,
  (id) => {
    if (Number.isInteger(id) && id > 0) void load(id)
  },
  { immediate: true },
)

function goBack(): void {
  void router.push({ name: 'AudioAlbums' })
}

function openArtist(id: number): void {
  void router.push({ name: 'AudioArtistDetail', params: { id } })
}

function refresh(): void {
  if (Number.isInteger(albumId.value) && albumId.value > 0) void load(albumId.value)
}

function playTrack(resourceId: number): void {
  play(resourceId, playlistIds.value)
}

function playAlbum(): void {
  const first = tracks.value[0]
  if (first) playTrack(first.resourceId)
}

function onUpdated(next: AudioAlbumDetail): void {
  replace(next)
}

async function changeCover(): Promise<void> {
  const updated = await chooseAlbumCover(albumId.value)
  if (updated) replace(updated)
}

async function clearCover(): Promise<void> {
  const updated = await removeAlbumCover(albumId.value)
  if (updated) replace(updated)
}

function openTrackScrape(track: AudioAlbumTrack): void {
  scrapeTrack.value = track
  trackScrapeOpen.value = true
}

function onTrackMetadataUpdated(): void {
  refresh()
}

function trackArtists(track: { artists?: { name: string; credit?: string | null }[] }): string {
  return audioArtistNames(track.artists) || t('audioUnknownArtist' /* i18n: 未知艺术家 */)
}
</script>

<template>
  <section class="sm-page audio-album-detail">
    <header class="sm-page__head">
      <div class="audio-album-detail__hero">
        <span v-if="album" class="audio-album-detail__cover">
          <img
            v-if="album.coverUrl"
            :src="audioImageSrc(album.coverUrl, album.coverPath)"
            :alt="t('audioAlbumCoverAlt' /* i18n: 专辑封面 */)"
          />
          <Icon v-else icon="mdi:album" aria-hidden="true" />
        </span>
        <div class="audio-album-detail__heading">
          <n-button size="small" quaternary @click="goBack">
            ← {{ t('audioBackToAlbums' /* i18n: 返回专辑 */) }}
          </n-button>
          <h2 class="sm-page__title audio-album-detail__name" :title="album?.title">
            {{ album?.title ?? t('audioAlbums' /* i18n: 专辑 */) }}
          </h2>
          <p v-if="album" class="audio-album-detail__meta">
            <template v-if="album.artists?.length">
              <span v-for="(artist, index) in album.artists" :key="artist.id">
                <button
                  type="button"
                  class="audio-album-detail__artist"
                  @click="openArtist(artist.id)"
                >
                  {{ audioCreditName(artist) }}
                </button>
                <span v-if="index < album.artists.length - 1"> / </span>
              </span>
            </template>
            <span v-else>{{ t('audioUnknownArtist' /* i18n: 未知艺术家 */) }}</span>
            <span>·</span>
            <span>{{ album.releaseDate || t('audioUnknownDate' /* i18n: 未知发行日期 */) }}</span>
            <span>·</span>
            <span>{{
              t('audioTrackCount' /* i18n: {count} 首曲目 */, { count: album.trackCount })
            }}</span>
            <span>·</span>
            <span>{{ formatAudioDuration(album.totalDuration) }}</span>
          </p>
          <div v-if="album" class="audio-album-detail__status">
            <span
              class="audio-album-detail__badge"
              :class="{ 'audio-album-detail__badge--matched': !!album.mbid }"
            >
              {{
                album.mbid
                  ? t('audioStatusMatched' /* i18n: 已匹配 MusicBrainz */)
                  : t('audioStatusLocal' /* i18n: 仅本地信息 */)
              }}
            </span>
            <span class="sm-hint">
              {{ t('source' /* i18n: 来源 */) }}：
              {{
                album.source === 'musicbrainz'
                  ? t('audioSourceMusicBrainz' /* i18n: MusicBrainz */)
                  : t('audioSourceLocal' /* i18n: 本地标签 */)
              }}
            </span>
            <span v-if="album.lastScrapedAt" class="sm-hint">
              {{
                t('audioLastScraped' /* i18n: 上次匹配：{time} */, {
                  time: album.lastScrapedAt,
                })
              }}
            </span>
          </div>
          <p v-if="album?.mbid" class="audio-album-detail__mbid">
            {{ t('audioMusicBrainzId' /* i18n: MusicBrainz ID：{mbid} */, { mbid: album.mbid }) }}
          </p>
        </div>
      </div>
      <div class="sm-actions">
        <n-button size="small" type="primary" :disabled="!tracks.length" @click="playAlbum">
          {{ t('audioPlayAlbum' /* i18n: 播放专辑 */) }}
        </n-button>
        <n-button
          v-if="album"
          size="small"
          :loading="imageBusy"
          :disabled="imageBusy || loading"
          @click="changeCover"
        >
          {{
            album.coverUrl
              ? t('audioChangeCover' /* i18n: 更换封面 */)
              : t('audioSetCover' /* i18n: 设置封面 */)
          }}
        </n-button>
        <n-button
          v-if="album?.coverUrl"
          size="small"
          quaternary
          :disabled="imageBusy || loading"
          @click="clearCover"
        >
          {{ t('audioRemoveCover' /* i18n: 移除封面 */) }}
        </n-button>
        <n-button size="small" :disabled="loading" @click="refresh">
          {{ t('refresh' /* i18n: 刷新 */) }}
        </n-button>
      </div>
    </header>

    <p v-if="error || imageError" class="sm-error-text">{{ error || imageError }}</p>
    <n-spin v-else-if="loading && !album" size="small" />
    <template v-else-if="album">
      <AudioScrapePanel :album="album" @updated="onUpdated" />
      <section class="sm-panel audio-album-detail__tracks">
        <div class="sm-panel__head">
          <strong class="sm-panel__title">
            {{ t('audioTrackList' /* i18n: 曲目 */) }}
          </strong>
          <span class="sm-hint">
            {{ t('audioTrackCount' /* i18n: {count} 首曲目 */, { count: tracks.length }) }}
          </span>
        </div>
        <p v-if="!tracks.length" class="sm-empty">
          {{ t('audioNoTracks' /* i18n: 专辑里还没有可显示的曲目。 */) }}
        </p>
        <div v-else class="audio-album-detail__track-list">
          <div
            v-for="track in tracks"
            :key="track.resourceId"
            class="audio-track-row"
            :class="{ 'audio-track-row--active': activeResourceId === track.resourceId }"
          >
            <button
              type="button"
              class="audio-track-row__play"
              @click="playTrack(track.resourceId)"
            >
              <span class="audio-track-row__number">{{ audioTrackPosition(track) }}</span>
              <span class="audio-track-row__main">
                <span class="audio-track-row__title">{{ track.title }}</span>
                <span class="audio-track-row__artists">{{ trackArtists(track) }}</span>
              </span>
              <span class="audio-track-row__duration">
                {{ formatAudioDuration(track.duration) }}
              </span>
              <span class="audio-track-row__action">
                <Icon
                  :icon="activeResourceId === track.resourceId ? 'mdi:volume-high' : 'mdi:play'"
                />
                {{
                  activeResourceId === track.resourceId
                    ? t('audioNowPlaying' /* i18n: 播放中 */)
                    : t('play' /* i18n: 播放 */)
                }}
              </span>
            </button>
            <n-button
              size="tiny"
              quaternary
              class="audio-track-row__scrape"
              @click="openTrackScrape(track)"
            >
              {{ t('audioTrackMetadata' /* i18n: 获取元数据 */) }}
            </n-button>
          </div>
        </div>
      </section>
      <AudioTrackScrapeModal
        v-model:show="trackScrapeOpen"
        :track="scrapeTrack"
        @updated="onTrackMetadataUpdated"
      />
    </template>
    <p v-else class="sm-empty">
      {{ t('audioAlbumNotFound' /* i18n: 专辑不存在，可能已移入回收站或尚未导入。 */) }}
    </p>
  </section>
</template>

<style scoped lang="less">
.audio-album-detail {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-4);
  height: 100%;
  overflow: auto;
}
.audio-album-detail__hero {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: var(--sm-space-4);
  min-width: 0;
  max-width: 100%;
}
.audio-album-detail__cover {
  display: grid;
  place-items: center;
  flex: none;
  width: 128px;
  height: 128px;
  overflow: hidden;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-lg);
  background: var(--sm-color-bg-muted);
  color: var(--sm-color-primary);
  font-size: var(--sm-font-2xl);
}
.audio-album-detail__cover img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.audio-album-detail__heading {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sm-space-2);
  min-width: 0;
  max-width: 100%;
}
.audio-album-detail__name {
  margin: 0;
  line-height: 1.25;
  overflow-wrap: anywhere;
}
.audio-album-detail__meta,
.audio-album-detail__status {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sm-space-2);
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.audio-album-detail__artist {
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--sm-color-primary);
  font: inherit;
  cursor: pointer;
}
.audio-album-detail__artist:hover {
  text-decoration: underline;
}
.audio-album-detail__badge {
  padding: 1px 7px;
  border: 1px solid var(--sm-color-border);
  border-radius: 999px;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}
.audio-album-detail__badge--matched {
  border-color: var(--sm-color-primary);
  color: var(--sm-color-primary);
}
.audio-album-detail__mbid {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  word-break: break-all;
}
.audio-album-detail__tracks {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
}
.audio-album-detail__track-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.audio-track-row {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  width: 100%;
  padding: 0 var(--sm-space-2) 0 0;
  border: 1px solid transparent;
  border-radius: var(--sm-radius-control);
  background: transparent;
  color: inherit;
}
.audio-track-row:hover,
.audio-track-row:focus-within {
  background: var(--sm-color-bg-muted);
}
.audio-track-row--active {
  border-color: var(--sm-color-primary);
  background: var(--sm-color-primary-soft);
}
.audio-track-row__play {
  display: grid;
  flex: 1;
  grid-template-columns: 42px minmax(0, 1fr) auto auto;
  align-items: center;
  gap: var(--sm-space-3);
  min-width: 0;
  padding: var(--sm-space-2) var(--sm-space-3);
  border: 0;
  border-radius: var(--sm-radius-control);
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}
.audio-track-row__scrape {
  flex: none;
}
.audio-track-row__number {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
  font-variant-numeric: tabular-nums;
}
.audio-track-row__main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.audio-track-row__title,
.audio-track-row__artists {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.audio-track-row__artists {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.audio-track-row__duration {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
  font-variant-numeric: tabular-nums;
}
.audio-track-row__action {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--sm-color-primary);
  font-size: var(--sm-font-sm);
}
</style>
