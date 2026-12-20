<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NSpin } from 'naive-ui'
import { Icon } from '@iconify/vue'
import { useAudioArtists } from '@/hooks/useAudioLibrary'
import { audioImageSrc } from '@/hooks/useAudioImageAssets'

const { t } = useI18n()
const router = useRouter()
const { artists, total, loading, loadingMore, error, query, load, loadMore } = useAudioArtists()

function openArtist(artistId: number): void {
  void router.push({ name: 'AudioArtistDetail', params: { id: artistId } })
}

onMounted(load)
</script>

<template>
  <section class="sm-page audio-artists">
    <header class="sm-page__head">
      <div>
        <h2 class="sm-page__title">{{ t('audioArtists' /* i18n: 艺术家 */) }}</h2>
        <p class="sm-page__desc">
          {{ t('audioArtistsHint' /* i18n: 按专辑艺术家与曲目艺人聚合。 */) }}
        </p>
      </div>
      <div class="sm-actions audio-artists__actions">
        <n-input
          v-model:value="query"
          size="small"
          clearable
          :placeholder="t('audioSearchArtistsPlaceholder' /* i18n: 搜索艺术家 */)"
          @keyup.enter="load"
        />
        <n-button size="small" type="primary" :loading="loading" @click="load">
          {{ t('search' /* i18n: 搜索 */) }}
        </n-button>
        <n-button size="small" quaternary :disabled="loading" @click="load">
          {{ t('refresh' /* i18n: 刷新 */) }}
        </n-button>
      </div>
    </header>

    <p v-if="error" class="sm-error-text">{{ error }}</p>
    <n-spin v-else-if="loading && !artists.length" size="small" />
    <template v-else>
      <p class="audio-artists__total">
        {{
          t('audioArtistCount' /* i18n: {count} 位艺术家 */, {
            count: total,
          })
        }}
      </p>
      <div v-if="artists.length" class="audio-artists__grid">
        <button
          v-for="artist in artists"
          :key="artist.id"
          type="button"
          class="audio-artist-card"
          @click="openArtist(artist.id)"
        >
          <img
            v-if="artist.imageUrl"
            class="audio-artist-card__avatar audio-artist-card__avatar--image"
            :src="audioImageSrc(artist.imageUrl, artist.imagePath)"
            :alt="t('audioArtistImageAlt' /* i18n: 艺术家头像 */)"
            loading="lazy"
          />
          <span v-else class="audio-artist-card__avatar" aria-hidden="true">
            <Icon icon="mdi:account-music" />
          </span>
          <span class="audio-artist-card__body">
            <strong class="audio-artist-card__name" :title="artist.name">{{ artist.name }}</strong>
            <span class="audio-artist-card__meta">
              {{ t('audioAlbumCount' /* i18n: {count} 张专辑 */, { count: artist.albumCount }) }}
              ·
              {{ t('audioTrackCount' /* i18n: {count} 首曲目 */, { count: artist.trackCount }) }}
            </span>
            <span v-if="artist.mbid" class="audio-artist-card__mbid">
              {{ t('audioStatusMatched' /* i18n: 已匹配 MusicBrainz */) }}
            </span>
          </span>
        </button>
      </div>
      <p v-else class="sm-empty">
        {{ t('audioArtistsEmpty' /* i18n: 暂无艺术家。导入带艺人标签的音频后，会出现在这里。 */) }}
      </p>
      <div v-if="artists.length < total" class="audio-artists__more">
        <n-button size="small" :loading="loadingMore" @click="loadMore">
          {{ t('loadMore' /* i18n: 加载更多 */) }}
        </n-button>
      </div>
    </template>
  </section>
</template>

<style scoped lang="less">
.audio-artists {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-4);
  height: 100%;
  overflow: auto;
}
.audio-artists__actions {
  min-width: min(320px, 100%);
}
.audio-artists__actions :deep(.n-input) {
  flex: 1;
}
.audio-artists__total {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.audio-artists__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: var(--sm-space-2);
}
.audio-artist-card {
  display: flex;
  align-items: center;
  gap: var(--sm-space-3);
  min-width: 0;
  padding: var(--sm-space-3);
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-lg);
  background: var(--sm-color-bg-surface);
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}
.audio-artist-card:hover,
.audio-artist-card:focus-visible {
  border-color: var(--sm-color-primary);
}
.audio-artist-card__avatar {
  display: grid;
  place-items: center;
  flex: none;
  width: 44px;
  height: 44px;
  border-radius: 50%;
  background: var(--sm-color-bg-muted);
  color: var(--sm-color-primary);
  font-size: var(--sm-font-xl);
}
.audio-artist-card__avatar--image {
  display: block;
  object-fit: cover;
}
.audio-artist-card__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.audio-artist-card__name {
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.audio-artist-card__meta,
.audio-artist-card__mbid {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.audio-artist-card__mbid {
  color: var(--sm-color-primary);
  font-size: var(--sm-font-xs);
}
.audio-artists__more {
  display: flex;
  justify-content: center;
}
</style>
