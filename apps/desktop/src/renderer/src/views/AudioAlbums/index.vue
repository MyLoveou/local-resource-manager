<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NSpin } from 'naive-ui'
import { notify } from '@/application/notify'
import AudioAlbumCard from '@/components/AudioAlbumCard/index.vue'
import { useAudioAlbums } from '@/hooks/useAudioLibrary'

const { t } = useI18n()
const router = useRouter()
const {
  albums,
  total,
  loading,
  loadingMore,
  organizing,
  error,
  query,
  load,
  loadMore,
  organizeExisting,
} = useAudioAlbums()

function openAlbum(albumId: number): void {
  void router.push({ name: 'AudioAlbumDetail', params: { id: albumId } })
}

async function organize(): Promise<void> {
  const result = await organizeExisting()
  if (result) {
    notify.toast.success(
      t(
        'audioOrganizeDone' /* i18n: 已扫描 {scanned} 首，整理 {organized} 首，跳过 {skipped} 首 */,
        result,
      ),
    )
  }
}

onMounted(load)
</script>

<template>
  <section class="sm-page audio-albums">
    <header class="sm-page__head">
      <div>
        <h2 class="sm-page__title">{{ t('audioAlbums' /* i18n: 专辑 */) }}</h2>
        <p class="sm-page__desc">
          {{ t('audioAlbumsHint' /* i18n: 按专辑聚合本地音频。可搜索专辑名或艺术家。 */) }}
        </p>
      </div>
      <div class="sm-actions audio-albums__actions">
        <n-input
          v-model:value="query"
          size="small"
          clearable
          :placeholder="t('audioSearchAlbumsPlaceholder' /* i18n: 搜索专辑或艺术家 */)"
          @keyup.enter="load"
        />
        <n-button size="small" type="primary" :loading="loading" @click="load">
          {{ t('search' /* i18n: 搜索 */) }}
        </n-button>
        <n-button size="small" quaternary :disabled="loading" @click="load">
          {{ t('refresh' /* i18n: 刷新 */) }}
        </n-button>
        <n-button
          size="small"
          secondary
          :loading="organizing"
          :disabled="loading || organizing"
          :title="
            t(
              'audioOrganizeExistingHint' /* i18n: 读取已有音频文件的专辑/歌手标签，补建进音乐专辑与艺术家。 */,
            )
          "
          @click="organize"
        >
          {{ t('audioOrganizeExisting' /* i18n: 整理现有音频 */) }}
        </n-button>
      </div>
    </header>

    <p v-if="error" class="sm-error-text">{{ error }}</p>
    <n-spin v-else-if="loading && !albums.length" size="small" />
    <template v-else>
      <p class="audio-albums__total">
        {{ t('audioAlbumCount' /* i18n: {count} 张专辑 */, { count: total }) }}
      </p>
      <div v-if="albums.length" class="audio-albums__grid">
        <AudioAlbumCard v-for="album in albums" :key="album.id" :album="album" @open="openAlbum" />
      </div>
      <p v-else class="sm-empty">
        {{ t('audioAlbumsEmpty' /* i18n: 暂无专辑。导入带专辑标签的音频后，会出现在这里。 */) }}
      </p>
      <div v-if="albums.length < total" class="audio-albums__more">
        <n-button size="small" :loading="loadingMore" @click="loadMore">
          {{ t('loadMore' /* i18n: 加载更多 */) }}
        </n-button>
      </div>
    </template>
  </section>
</template>

<style scoped lang="less">
.audio-albums {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-4);
  height: 100%;
  overflow: auto;
}
.audio-albums__actions {
  min-width: min(360px, 100%);
}
.audio-albums__actions :deep(.n-input) {
  flex: 1;
}
.audio-albums__total {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.audio-albums__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(290px, 1fr));
  gap: var(--sm-space-3);
}
.audio-albums__more {
  display: flex;
  justify-content: center;
}
</style>
