<script setup lang="ts">
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { NButton, NSpin } from 'naive-ui'
import { Icon } from '@iconify/vue'
import AudioAlbumCard from '@/components/AudioAlbumCard/index.vue'
import AudioArtistScrapePanel from '@/components/AudioArtistScrapePanel/index.vue'
import { useAudioArtistDetail } from '@/hooks/useAudioLibrary'
import { audioImageSrc, useAudioImageAssets } from '@/hooks/useAudioImageAssets'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { artist, loading, error, load, replace } = useAudioArtistDetail()
const {
  busy: imageBusy,
  error: imageError,
  chooseArtistImage,
  removeArtistImage,
} = useAudioImageAssets()
const artistId = computed(() => Number(route.params.id))

watch(
  artistId,
  (id) => {
    if (Number.isInteger(id) && id > 0) void load(id)
  },
  { immediate: true },
)

function goBack(): void {
  void router.push({ name: 'AudioArtists' })
}

function openAlbum(id: number): void {
  void router.push({ name: 'AudioAlbumDetail', params: { id } })
}

async function changeImage(): Promise<void> {
  const updated = await chooseArtistImage(artistId.value)
  if (updated) replace(updated)
}

async function clearImage(): Promise<void> {
  const updated = await removeArtistImage(artistId.value)
  if (updated) replace(updated)
}
</script>

<template>
  <section class="sm-page audio-artist-detail">
    <header class="sm-page__head">
      <div class="audio-artist-detail__heading">
        <n-button size="small" quaternary @click="goBack">
          ← {{ t('audioBackToArtists' /* i18n: 返回艺术家 */) }}
        </n-button>
        <div class="audio-artist-detail__title-row">
          <img
            v-if="artist?.imageUrl"
            class="audio-artist-detail__avatar audio-artist-detail__avatar--image"
            :src="audioImageSrc(artist?.imageUrl, artist?.imagePath)"
            :alt="t('audioArtistImageAlt' /* i18n: 艺术家头像 */)"
          />
          <span v-else class="audio-artist-detail__avatar" aria-hidden="true">
            <Icon icon="mdi:account-music" />
          </span>
          <div class="audio-artist-detail__heading-text">
            <h2 class="sm-page__title audio-artist-detail__name" :title="artist?.name">
              {{ artist?.name ?? t('audioArtists' /* i18n: 艺术家 */) }}
            </h2>
            <p v-if="artist?.sortName && artist.sortName !== artist.name" class="sm-page__desc">
              {{ artist.sortName }}
            </p>
          </div>
        </div>
        <p v-if="artist" class="audio-artist-detail__meta">
          {{ t('audioAlbumCount' /* i18n: {count} 张专辑 */, { count: artist.albumCount }) }}
          ·
          {{ t('audioTrackCount' /* i18n: {count} 首曲目 */, { count: artist.trackCount }) }}
        </p>
        <p v-if="artist?.mbid" class="audio-artist-detail__mbid">
          {{ t('audioMusicBrainzId' /* i18n: MusicBrainz ID：{mbid} */, { mbid: artist.mbid }) }}
        </p>
      </div>
      <div class="sm-actions">
        <n-button
          v-if="artist"
          size="small"
          :loading="imageBusy"
          :disabled="imageBusy || loading"
          @click="changeImage"
        >
          {{
            artist.imageUrl
              ? t('audioChangeArtistImage' /* i18n: 更换头像 */)
              : t('audioSetArtistImage' /* i18n: 设置头像 */)
          }}
        </n-button>
        <n-button
          v-if="artist?.imageUrl"
          size="small"
          quaternary
          :disabled="imageBusy || loading"
          @click="clearImage"
        >
          {{ t('audioRemoveArtistImage' /* i18n: 移除头像 */) }}
        </n-button>
        <n-button size="small" :disabled="loading" @click="load(artistId)">
          {{ t('refresh' /* i18n: 刷新 */) }}
        </n-button>
      </div>
    </header>

    <p v-if="error || imageError" class="sm-error-text">{{ error || imageError }}</p>
    <n-spin v-else-if="loading && !artist" size="small" />
    <template v-else-if="artist">
      <AudioArtistScrapePanel :artist="artist" @updated="replace" />
      <div v-if="artist.albums?.length" class="audio-artist-detail__grid">
        <AudioAlbumCard
          v-for="album in artist.albums"
          :key="album.id"
          :album="album"
          @open="openAlbum"
        />
      </div>
      <p v-else class="sm-empty">
        {{ t('audioAlbumsEmpty' /* i18n: 暂无专辑。导入带专辑标签的音频后，会出现在这里。 */) }}
      </p>
    </template>
    <p v-else class="sm-empty">
      {{ t('audioArtistNotFound' /* i18n: 艺术家不存在，或没有可浏览的专辑与曲目。 */) }}
    </p>
  </section>
</template>

<style scoped lang="less">
.audio-artist-detail {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-4);
  height: 100%;
  overflow: auto;
}
.audio-artist-detail__heading {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sm-space-2);
}
.audio-artist-detail__title-row {
  display: flex;
  align-items: flex-start;
  gap: var(--sm-space-3);
  max-width: 100%;
  min-width: 0;
}
.audio-artist-detail__heading-text {
  min-width: 0;
}
.audio-artist-detail__name {
  margin: 0;
  line-height: 1.25;
  overflow-wrap: anywhere;
}
.audio-artist-detail__avatar {
  display: grid;
  place-items: center;
  width: 48px;
  height: 48px;
  border-radius: 50%;
  overflow: hidden;
  background: var(--sm-color-bg-muted);
  color: var(--sm-color-primary);
  font-size: var(--sm-font-xl);
}
.audio-artist-detail__avatar--image {
  display: block;
  object-fit: cover;
}
.audio-artist-detail__meta,
.audio-artist-detail__mbid {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.audio-artist-detail__mbid {
  color: var(--sm-color-primary);
}
.audio-artist-detail__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(290px, 1fr));
  gap: var(--sm-space-3);
}
</style>
