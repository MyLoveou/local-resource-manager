<template>
  <div class="episode-list">
    <details v-if="resourceId != null">
      <summary>{{ t('appendSeriesEpisode' /* i18n: 追加剧集 */) }}</summary>
      <form @submit.prevent="append">
        <label
          >{{ t('assignmentSeason' /* i18n: 季号 */) }}
          <input v-model.number="newSeason" type="number" min="0" max="9999" required
        /></label>
        <label
          >{{ t('assignmentEpisode' /* i18n: 集号 */) }}
          <input v-model.number="newEpisode" type="number" min="0" max="9999" required
        /></label>
        <button :disabled="busy">{{ t('chooseEpisodeVideo' /* i18n: 选择视频并追加 */) }}</button>
      </form>
    </details>
    <div class="episode-list__bar">
      <span class="episode-list__hint">{{ summary }}</span>
      <button type="button" class="episode-list__action" :disabled="busy" @click="backfill">
        {{ t('fillMissingCovers' /* i18n: 补封面 */) }}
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
        {{
          t('hardcodedCSeasonNumber' /* i18n: 第 {season} 季 */, { season: season.seasonNumber })
        }}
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
          {{ t('scrapeThisSeason' /* i18n: 刮削本季 */) }}
        </button>
        <button
          v-if="(season.episodes?.length ?? 0) > 0"
          type="button"
          class="episode-list__action"
          :disabled="busy"
          @click="renameSeasonFiles(season.seasonNumber)"
        >
          {{ t('renameEpisodeFiles' /* i18n: 规范命名 */) }}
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
                :title="t('subtitlesAvailable' /* i18n: 有字幕 */)"
                >{{ t('subtitles' /* i18n: 字幕 */) }}</span
              >
              <span v-if="ep.subtitleGroup" class="episode-card__group" :title="ep.subtitleGroup">
                {{ ep.subtitleGroup }}
              </span>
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
            @select="(key: string) => onAction(ep, key, season.seasonNumber)"
          >
            <button
              type="button"
              class="episode-card__more"
              :disabled="busy"
              :title="t('more' /* i18n: 更多 */)"
            >
              ⋯
            </button>
          </n-dropdown>
        </div>
      </div>
    </section>
    <ExtraGrid
      :extras="extras"
      :resource-id="resourceId"
      :resolve-url="resolveLibraryMediaUrl"
      @play="$emit('play', $event)"
      @refresh="emit('refresh')"
    />
    <EpisodeVersionsModal
      v-model:show="versionsOpen"
      :resource-id="resourceId ?? 0"
      :episode-id="versionsTarget?.id ?? 0"
      :episode-number="versionsTarget?.episodeNumber ?? 0"
      @changed="$emit('refresh')"
    />
    <EpisodeBatchModal
      v-model:show="batchOpen"
      :resource-id="resourceId ?? 0"
      :seasons="seasons"
      @changed="$emit('refresh')"
    />
    <n-modal
      v-model:show="renameOpen"
      preset="card"
      :title="t('editEpisodeNumber' /* i18n: 修改集号 */)"
      style="width: 320px"
    >
      <form class="episode-list__rename" @submit.prevent="submitRename">
        <label
          >{{ t('assignmentSeason' /* i18n: 季号 */) }}
          <n-input-number v-model:value="renameSeason" :min="0" :max="9999" />
        </label>
        <label
          >{{ t('assignmentEpisode' /* i18n: 集号 */) }}
          <n-input-number v-model:value="renameEpisode" :min="0" :max="9999" />
        </label>
        <div class="episode-list__rename-actions">
          <n-button attr-type="button" @click="renameOpen = false">
            {{ t('cancel' /* i18n: 取消 */) }}
          </n-button>
          <n-button type="primary" attr-type="submit" :disabled="busy" :loading="busy">
            {{ t('save' /* i18n: 保存 */) }}
          </n-button>
        </div>
      </form>
    </n-modal>
    <n-modal
      v-model:show="groupOpen"
      preset="card"
      :title="t('editSubtitleGroup' /* i18n: 字幕组 */)"
      style="width: 360px"
    >
      <form class="episode-list__rename" @submit.prevent="submitGroup">
        <label
          >{{ t('subtitleGroup' /* i18n: 字幕组 */) }}
          <n-input v-model:value="groupValue" :maxlength="40" clearable />
        </label>
        <div class="episode-list__rename-actions">
          <n-button type="primary" attr-type="submit" :disabled="busy" :loading="busy">
            {{ t('save' /* i18n: 保存 */) }}
          </n-button>
        </div>
      </form>
    </n-modal>
  </div>
</template>
<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, ref } from 'vue'
import {
  appendEpisode,
  moveEpisodeToExtra,
  removeEpisode,
  renameEpisodeFiles,
  replaceEpisode,
  updateEpisode,
  updateEpisodeGroup,
} from '@/hooks/useEpisodeMaintenance'
import { NButton, NDropdown, NInput, NInputNumber, NModal } from 'naive-ui'
import ExtraGrid from './ExtraGrid.vue'
import EpisodeVersionsModal from '@/components/EpisodeVersionsModal/index.vue'
import EpisodeBatchModal from '@/components/EpisodeBatchModal/index.vue'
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
  name: t('images' /* i18n: 图片 */),
  extensions: ['jpg', 'jpeg', 'png', 'webp'],
}
const SUBTITLE_FILTER = {
  name: t('subtitles' /* i18n: 字幕 */),
  extensions: ['srt', 'vtt', 'ass', 'ssa'],
}
const newSeason = ref(1)
const newEpisode = ref(1)
const renameOpen = ref(false)
const renameTarget = ref<number | null>(null)
const renameSeason = ref(1)
const renameEpisode = ref(1)
const groupOpen = ref(false)
const groupTarget = ref<number | null>(null)
const groupValue = ref('')
const versionsOpen = ref(false)
const versionsTarget = ref<SeriesEpisode | null>(null)
const batchOpen = ref(false)
async function append() {
  if (busy.value || props.resourceId == null) return
  busy.value = true
  try {
    if (await appendEpisode(props.resourceId, newSeason.value, newEpisode.value)) {
      newEpisode.value++
      emit('refresh')
    }
  } catch (e) {
    notify.toast.error(String(e))
  } finally {
    busy.value = false
  }
}
async function submitRename(): Promise<void> {
  if (busy.value || props.resourceId == null || renameTarget.value == null) return
  busy.value = true
  try {
    await updateEpisode(
      props.resourceId,
      renameTarget.value,
      renameSeason.value,
      renameEpisode.value,
    )
    notify.toast.success(t('episodeNumberUpdated' /* i18n: 已修改集号 */))
    renameOpen.value = false
    emit('refresh')
  } catch {
    notify.toast.error(t('operationFailed' /* i18n: 操作失败 */))
  } finally {
    busy.value = false
  }
}
async function submitGroup(): Promise<void> {
  if (busy.value || props.resourceId == null || groupTarget.value == null) return
  busy.value = true
  try {
    await updateEpisodeGroup(props.resourceId, groupTarget.value, groupValue.value.trim())
    notify.toast.success(t('episodeGroupUpdated' /* i18n: 已更新字幕组 */))
    groupOpen.value = false
    emit('refresh')
  } catch {
    notify.toast.error(t('operationFailed' /* i18n: 操作失败 */))
  } finally {
    busy.value = false
  }
}
async function renameSeasonFiles(season: number): Promise<void> {
  if (busy.value || props.resourceId == null) return
  const confirmed = await notify.confirm({
    title: t('renameEpisodeFiles' /* i18n: 规范命名 */),
    content: t(
      'renameEpisodeFilesConfirm' /* i18n: 将本季文件改为「标题 SxxEyy」；只改库内文件，不会删除文件，但重命名后不可自动还原。 */,
    ),
  })
  if (!confirmed) return
  busy.value = true
  try {
    const renamed = await renameEpisodeFiles(props.resourceId, season)
    if (renamed > 0) {
      notify.toast.success(
        t('renameEpisodeFilesDone' /* i18n: 已重命名 {count} 个文件 */, { count: renamed }),
      )
    } else {
      notify.toast.info(t('renameEpisodeFilesNone' /* i18n: 文件名已是规范格式 */))
    }
    emit('refresh')
  } catch {
    notify.toast.error(t('operationFailed' /* i18n: 操作失败 */))
  } finally {
    busy.value = false
  }
}
const cardOptions = [
  { key: 'batch', label: t('episodeBatchEdit' /* i18n: 批量调整集号 */) },
  { key: 'versions', label: t('episodeVersions' /* i18n: 版本管理 */) },
  { key: 'toExtra', label: t('moveToExtra' /* i18n: 转为特典 */) },
  { key: 'remove', label: t('removeEpisode' /* i18n: 移除该集 */) },
  { key: 'rename', label: t('editEpisodeNumber' /* i18n: 修改集号 */) },
  { key: 'group', label: t('editSubtitleGroup' /* i18n: 字幕组 */) },
  { key: 'replace', label: t('replaceEpisodeFile' /* i18n: 替换文件 */) },
  {
    label: t('changeCover2' /* i18n: 换封面 */),
    key: 'cover',
  },
  {
    label: t('restoreDefaultCover' /* i18n: 恢复默认封面 */),
    key: 'clear',
  },
  {
    label: t('addSubtitles' /* i18n: 加字幕 */),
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
  if (!total) return t('noEpisodesYet' /* i18n: 暂无集 */)
  return t(
    'name1EpisodesCoversName2SubtitlesName3' /* i18n: {name1} 集 · 封面 {name2} · 字幕 {name3} */,
    {
      name1: total,
      name2: withCover.value,
      name3: withSubs.value,
    },
  )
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
      t('name1Episodes' /* i18n: {name1} 集 */, {
        name1: eps,
      }),
    )
  if (catalog.date) parts.push(catalog.date)
  if (catalog.siteScore)
    parts.push(
      t('name1Min' /* i18n: {name1} 分 */, {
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
async function onAction(ep: SeriesEpisode, key: string, seasonNumber: number): Promise<void> {
  if (props.resourceId == null || ep.id == null || busy.value) return
  busy.value = true
  try {
    if (key === 'batch') {
      batchOpen.value = true
      return
    }
    if (key === 'versions') {
      versionsTarget.value = ep
      versionsOpen.value = true
      return
    }
    if (key === 'toExtra') {
      if (
        !(await notify.confirm({
          title: t('moveToExtra' /* i18n: 转为特典 */),
          content: t(
            'moveToExtraNotice' /* i18n: 将该集转为特典并保留文件？字幕关联会被清除，有备选版本时需先移除。 */,
          ),
        }))
      )
        return
      await moveEpisodeToExtra(props.resourceId, ep.id)
      notify.toast.success(t('movedToExtra' /* i18n: 已转为特典 */))
    } else if (key === 'remove') {
      if (
        !(await notify.confirm({
          title: t('removeEpisode' /* i18n: 移除该集 */),
          content: t(
            'removeEpisodeNotice' /* i18n: 从作品移除此集并清除其播放进度和字幕关联？源文件将保留。 */,
          ),
        }))
      )
        return
      await removeEpisode(props.resourceId, ep.id)
    } else if (key === 'cover') {
      const paths = (await window.electron.selectFiles([IMAGE_FILTER])) ?? []
      if (!paths[0]) return
      await updateEpisodeCover(ep.id, {
        imagePath: paths[0],
      })
      notify.toast.success(t('episodeCoverChanged' /* i18n: 已更换该集封面 */))
    } else if (key === 'clear') {
      await updateEpisodeCover(ep.id, {
        clear: true,
      })
      notify.toast.success(t('defaultCoverRestored' /* i18n: 已恢复默认封面 */))
    } else if (key === 'subtitle') {
      const paths = (await window.electron.selectFiles([SUBTITLE_FILTER])) ?? []
      if (!paths[0]) return
      await attachSubtitle(props.resourceId, paths[0], ep.id)
      notify.toast.success(t('subtitlesAdded' /* i18n: 已添加字幕 */))
    } else if (key === 'group') {
      groupTarget.value = ep.id
      groupValue.value = ep.subtitleGroup ?? ''
      groupOpen.value = true
      return
    } else if (key === 'rename') {
      renameTarget.value = ep.id
      renameSeason.value = seasonNumber
      renameEpisode.value = ep.episodeNumber
      renameOpen.value = true
      return
    } else if (key === 'replace') {
      if (
        !(await notify.confirm({
          title: t('replaceEpisodeFile' /* i18n: 替换文件 */),
          content: t(
            'replaceEpisodeFileNotice' /* i18n: 替换后原文件将被删除，播放进度与字幕关联保留。继续？ */,
          ),
        }))
      )
        return
      if (!(await replaceEpisode(props.resourceId, ep.id))) return
      notify.toast.success(t('episodeFileReplaced' /* i18n: 已替换文件 */))
    }
    emit('refresh')
  } catch {
    notify.toast.error(t('operationFailed' /* i18n: 操作失败 */))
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
      notify.toast.info(t('allEpisodesAlreadyHaveCovers' /* i18n: 所有集都已有封面 */))
    } else {
      notify.toast.success(
        t('addedCoversForName1EpisodesFailed' /* i18n: 补了 {name1} 集封面，失败 {name2} 集 */, {
          name1: result.generated,
          name2: result.failed,
        }),
      )
    }
    emit('refresh')
  } catch {
    notify.toast.error(t('failedToFillMissingCovers' /* i18n: 补封面失败 */))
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
  width: 80px;
  height: 120px;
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
  aspect-ratio: 12 / 9;
  object-fit: cover;
  background: var(--sm-color-bg-muted);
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

.episode-card__group {
  max-width: 96px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--sm-color-text-muted);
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

.episode-list__rename {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.episode-list__rename label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 13px;
}

.episode-list__rename-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 4px;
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
