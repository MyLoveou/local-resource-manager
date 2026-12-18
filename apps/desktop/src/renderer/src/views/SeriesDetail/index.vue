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
      <button v-if="resource" type="button" class="series-detail__back" @click="openEdit">
        {{ t('editSeriesInfo' /* i18n: 编辑系列资料 */) }}
      </button>
    </header>

    <DetailStats :items="stats" />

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

    <n-modal
      v-model:show="editOpen"
      class="sm-dialog--sm"
      preset="card"
      :title="t('editSeriesInfo' /* i18n: 编辑系列资料 */)"
    >
      <div class="series-detail__form">
        <label>{{ t('seriesTitleLabel' /* i18n: 系列标题 */) }}</label>
        <n-input v-model:value="editTitle" :maxlength="200" />
        <label>{{ t('seriesSynopsisLabel' /* i18n: 系列简介 */) }}</label>
        <n-input v-model:value="editSynopsis" type="textarea" :rows="6" />
      </div>
      <template #footer>
        <div class="series-detail__actions">
          <n-button @click="editOpen = false">{{ t('cancel' /* i18n: 取消 */) }}</n-button>
          <n-button type="primary" :loading="saving" @click="saveEdit">
            {{ t('save' /* i18n: 保存 */) }}
          </n-button>
        </div>
      </template>
    </n-modal>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { computed } from 'vue'
import { NButton, NInput, NModal } from 'naive-ui'
import { useSeriesEdit } from '@/hooks/useSeriesEdit'
const { t } = useI18n()
import { RESOURCE_TYPE_LABEL } from '@/domain'
import EpisodeList from '@/components/EpisodeList/index.vue'
import DetailStats from '@/components/DetailStats/index.vue'
import SeasonScrape from '@/components/SeasonScrape/index.vue'
import { useSeriesDetail } from '@/hooks/useSeriesDetail'

const {
  resource,
  error,
  canScrapeSeason,
  scrapeOpen,
  scrapeSeason,
  scrapeSeasonTitle,
  selectedFileId,
  coverSrc,
  hasEpisodes,
  counts,
  load,
  playEpisode,
  goBack,
  onSelectEpisode,
  openSeasonPanel,
  openSeasonScrape,
} = useSeriesDetail()
const stats = computed(() => {
  const seasons = resource.value?.seasons ?? []
  const episodes = seasons.reduce((total, season) => total + (season.episodes ?? []).length, 0)
  return [
    { label: t('seasons' /* i18n: 季 */), value: seasons.length },
    { label: t('episodes' /* i18n: 集数 */), value: episodes },
    { label: t('extras' /* i18n: 特典 */), value: (resource.value?.extras ?? []).length },
  ]
})

const { editOpen, editTitle, editSynopsis, saving, openEdit, saveEdit } = useSeriesEdit(
  resource,
  load,
)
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

.series-detail__form {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.series-detail__form label {
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}

.series-detail__actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
</style>
