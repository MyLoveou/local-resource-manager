<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { NButton, NSpin } from 'naive-ui'
import AudioAlbumCard from '@/components/AudioAlbumCard/index.vue'
import { useAudioTimeline } from '@/hooks/useAudioLibrary'

const { t } = useI18n()
const router = useRouter()
const { timeline, loading, loadingMore, error, load, loadMore } = useAudioTimeline()

function openAlbum(albumId: number): void {
  void router.push({ name: 'AudioAlbumDetail', params: { id: albumId } })
}

onMounted(load)
</script>

<template>
  <section class="sm-page audio-timeline">
    <header class="sm-page__head">
      <div>
        <h2 class="sm-page__title">
          {{ t('audioTimeline' /* i18n: 音频时间线 */) }}
        </h2>
        <p class="sm-page__desc">
          {{
            t(
              'audioTimelineHint' /* i18n: 按专辑发行日倒序排列；缺少日期时单独列出，不猜测日期。 */,
            )
          }}
        </p>
      </div>
      <n-button size="small" :disabled="loading" @click="load">
        {{ t('refresh' /* i18n: 刷新 */) }}
      </n-button>
    </header>

    <p v-if="error" class="sm-error-text">{{ error }}</p>
    <n-spin v-if="loading && !timeline" size="small" />
    <template v-else-if="timeline">
      <p class="audio-timeline__total">
        {{ t('audioAlbumCount' /* i18n: {count} 张专辑 */, { count: timeline.total }) }}
      </p>
      <template v-if="timeline.total > 0">
        <section v-for="day in timeline.days ?? []" :key="day.date" class="audio-timeline__group">
          <div class="audio-timeline__group-head">
            <h3>{{ day.date }}</h3>
            <span>{{ t('audioAlbumCount' /* i18n: {count} 张专辑 */, { count: day.count }) }}</span>
          </div>
          <div class="audio-timeline__grid">
            <AudioAlbumCard
              v-for="album in day.albums ?? []"
              :key="album.id"
              :album="album"
              @open="openAlbum"
            />
          </div>
        </section>
        <section v-if="timeline.unknownAlbums?.length" class="audio-timeline__group">
          <div class="audio-timeline__group-head">
            <h3>{{ t('audioUnknownDate' /* i18n: 未知发行日期 */) }}</h3>
            <span>
              {{
                t('audioAlbumCount' /* i18n: {count} 张专辑 */, {
                  count: timeline.unknownAlbums.length,
                })
              }}
            </span>
          </div>
          <div class="audio-timeline__grid">
            <AudioAlbumCard
              v-for="album in timeline.unknownAlbums"
              :key="album.id"
              :album="album"
              @open="openAlbum"
            />
          </div>
        </section>
        <div v-if="timeline.hasMore" class="audio-timeline__more">
          <n-button size="small" :loading="loadingMore" @click="loadMore">
            {{ t('loadMore' /* i18n: 加载更多 */) }}
          </n-button>
        </div>
      </template>
      <p v-else class="sm-empty">
        {{
          t(
            'audioTimelineEmpty' /* i18n: 暂无带发行日期的专辑。可先导入音频，或在专辑详情中匹配 MusicBrainz。 */,
          )
        }}
      </p>
    </template>
  </section>
</template>

<style scoped lang="less">
.audio-timeline {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-4);
  height: 100%;
  overflow: auto;
}
.audio-timeline__total {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.audio-timeline__group {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
}
.audio-timeline__group-head {
  display: flex;
  align-items: baseline;
  gap: var(--sm-space-3);
  padding-bottom: var(--sm-space-1);
  border-bottom: 1px solid var(--sm-color-border);
}
.audio-timeline__group-head h3 {
  margin: 0;
  font-size: var(--sm-font-lg);
}
.audio-timeline__group-head span {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.audio-timeline__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(290px, 1fr));
  gap: var(--sm-space-3);
}
.audio-timeline__more {
  display: flex;
  justify-content: center;
}
</style>
