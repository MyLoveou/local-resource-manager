<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { Icon } from '@iconify/vue'
import {
  audioAlbumArtistLine,
  formatAudioDuration,
  type AudioAlbum,
} from '@/domain/audioOrganization'
import { audioImageSrc } from '@/hooks/useAudioImageAssets'

const props = defineProps<{ album: AudioAlbum }>()
const emit = defineEmits<{ open: [albumId: number] }>()
const { t } = useI18n()

function artistLine(): string {
  return audioAlbumArtistLine(props.album) || t('audioUnknownArtist' /* i18n: 未知艺术家 */)
}
</script>

<template>
  <button type="button" class="audio-album-card" @click="emit('open', album.id)">
    <span class="audio-album-card__art" aria-hidden="true">
      <img
        v-if="album.coverUrl"
        :src="audioImageSrc(album.coverUrl, album.coverPath)"
        :alt="t('audioAlbumCoverAlt' /* i18n: 专辑封面 */)"
        loading="lazy"
      />
      <Icon v-else icon="mdi:album" />
    </span>
    <span class="audio-album-card__body">
      <span class="audio-album-card__head">
        <strong class="audio-album-card__title" :title="album.title">{{ album.title }}</strong>
        <span
          class="audio-album-card__badge"
          :class="{ 'audio-album-card__badge--matched': !!album.mbid }"
        >
          {{
            album.mbid
              ? t('audioStatusMatched' /* i18n: 已匹配 MusicBrainz */)
              : t('audioStatusLocal' /* i18n: 仅本地信息 */)
          }}
        </span>
      </span>
      <span class="audio-album-card__artist">{{ artistLine() }}</span>
      <span class="audio-album-card__meta">
        {{ album.releaseDate || t('audioUnknownDate' /* i18n: 未知发行日期 */) }} ·
        {{ t('audioTrackCount' /* i18n: {count} 首曲目 */, { count: album.trackCount }) }} ·
        {{ formatAudioDuration(album.totalDuration) }}
      </span>
    </span>
  </button>
</template>

<style scoped lang="less">
.audio-album-card {
  display: flex;
  align-items: center;
  gap: var(--sm-space-3);
  width: 100%;
  min-width: 0;
  padding: var(--sm-space-3);
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-lg);
  background: var(--sm-color-bg-surface);
  color: var(--sm-color-text);
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition:
    border-color 0.15s ease,
    transform 0.15s ease;
}

.audio-album-card:hover,
.audio-album-card:focus-visible {
  border-color: var(--sm-color-primary);
  transform: translateY(-1px);
}

.audio-album-card__art {
  display: grid;
  place-items: center;
  flex: none;
  width: 52px;
  height: 52px;
  border-radius: var(--sm-radius-control);
  overflow: hidden;
  background: var(--sm-color-bg-muted);
  color: var(--sm-color-primary);
  font-size: var(--sm-font-2xl);
}

.audio-album-card__art img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.audio-album-card__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.audio-album-card__head {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  min-width: 0;
}

.audio-album-card__title {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.audio-album-card__badge {
  flex: none;
  padding: 1px 6px;
  border: 1px solid var(--sm-color-border);
  border-radius: 999px;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}

.audio-album-card__badge--matched {
  border-color: var(--sm-color-primary);
  color: var(--sm-color-primary);
}

.audio-album-card__artist,
.audio-album-card__meta {
  overflow: hidden;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.audio-album-card__meta {
  font-size: var(--sm-font-xs);
}
</style>
