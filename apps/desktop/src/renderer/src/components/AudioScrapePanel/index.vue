<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput } from 'naive-ui'
import { useAudioScrape } from '@/hooks/useAudioScrape'
import type { AudioAlbumDetail } from '@/domain/audioOrganization'

const props = defineProps<{ album: AudioAlbumDetail }>()
const emit = defineEmits<{ updated: [album: AudioAlbumDetail] }>()
const { t } = useI18n()
const query = ref('')
const searched = ref(false)
const {
  candidates,
  selectedMbid,
  preview,
  searching,
  previewing,
  confirming,
  error,
  confirmed,
  search,
  selectCandidate,
  confirm: confirmPreview,
} = useAudioScrape()

const mappingRows = computed(() => {
  const current = preview.value
  if (!current) return []
  const localById = new Map((current.album.tracks ?? []).map((track) => [track.resourceId, track]))
  return (current.mappings ?? []).map((mapping) => {
    const local = localById.get(mapping.resourceId)
    const remote =
      mapping.candidateIndex == null ? undefined : current.release.tracks?.[mapping.candidateIndex]
    return {
      resourceId: mapping.resourceId,
      localTitle: local?.title ?? `#${mapping.resourceId}`,
      candidateTitle: remote?.title ?? null,
      matched: mapping.matched,
      matchBy: mapping.matchBy,
    }
  })
})
const matchedCount = computed(() => mappingRows.value.filter((row) => row.matched).length)
const candidateTrackCount = computed(() => preview.value?.release.tracks?.length ?? 0)

async function runSearch(): Promise<void> {
  searched.value = true
  await search(props.album.id, query.value)
}

async function choose(mbid: string): Promise<void> {
  await selectCandidate(props.album.id, mbid)
}

async function applyConfirmed(): Promise<void> {
  const updated = await confirmPreview(props.album.id)
  if (updated) emit('updated', updated)
}

function matchLabel(matchBy?: string | null): string {
  if (matchBy === 'disc_track') {
    return t('audioScrapeMatchByDiscTrack' /* i18n: 盘号/曲号匹配 */)
  }
  if (matchBy === 'title') return t('audioScrapeMatchByTitle' /* i18n: 标题匹配 */)
  return ''
}
</script>

<template>
  <section class="sm-panel audio-scrape">
    <div>
      <h3 class="audio-scrape__title">
        {{ t('audioScrapeTitle' /* i18n: MusicBrainz 匹配 */) }}
      </h3>
      <p class="sm-hint">
        {{
          t(
            'audioScrapeHint' /* i18n: 先搜索并选择候选预览，再确认补齐。只补空缺字段，不覆盖已有标题、艺术家与曲序。 */,
          )
        }}
      </p>
    </div>
    <div class="audio-scrape__search">
      <n-input
        v-model:value="query"
        size="small"
        clearable
        :disabled="searching || confirming"
        :placeholder="t('audioScrapeQueryPlaceholder' /* i18n: 留空时按当前专辑名与艺术家搜索 */)"
        @keyup.enter="runSearch"
      />
      <n-button
        size="small"
        type="primary"
        :loading="searching"
        :disabled="previewing || confirming"
        @click="runSearch"
      >
        {{
          searching
            ? t('audioScrapeSearching' /* i18n: 正在搜索候选… */)
            : t('audioSearchMusicBrainz' /* i18n: 搜索 MusicBrainz */)
        }}
      </n-button>
    </div>
    <p v-if="error" class="sm-error-text">{{ error }}</p>
    <p v-if="confirmed" class="audio-scrape__success">
      {{ t('audioScrapeConfirmed' /* i18n: 已确认并补齐缺失字段，专辑信息已刷新。 */) }}
    </p>
    <p v-else-if="searching" class="sm-hint">
      {{ t('audioScrapeSearching' /* i18n: 正在搜索候选… */) }}
    </p>
    <p v-else-if="searched && !candidates.length" class="sm-hint">
      {{
        t(
          'audioScrapeNoCandidates' /* i18n: 没有找到候选。可尝试填写更精确的专辑名或艺术家后重新搜索。 */,
        )
      }}
    </p>
    <div v-if="candidates.length" class="audio-scrape__candidates">
      <p v-if="!selectedMbid" class="sm-hint">
        {{ t('audioScrapeChoose' /* i18n: 选择一个候选查看曲目匹配和写入预览。 */) }}
      </p>
      <button
        v-for="candidate in candidates"
        :key="candidate.mbid"
        type="button"
        class="audio-scrape__candidate"
        :class="{ 'audio-scrape__candidate--active': selectedMbid === candidate.mbid }"
        :disabled="previewing || confirming"
        @click="choose(candidate.mbid)"
      >
        <span class="audio-scrape__candidate-title">{{ candidate.title }}</span>
        <span class="audio-scrape__candidate-meta">
          {{ candidate.artistCredit || t('audioUnknownArtist' /* i18n: 未知艺术家 */) }} ·
          {{ candidate.releaseDate || t('audioUnknownDate' /* i18n: 未知发行日期 */) }}
          <template v-if="candidate.score != null">
            ·
            {{ t('audioScore' /* i18n: 相关度 {score} */, { score: Math.round(candidate.score) }) }}
          </template>
        </span>
      </button>
    </div>
    <p v-if="previewing" class="sm-hint">
      {{ t('audioScrapePreviewing' /* i18n: 正在读取候选详情… */) }}
    </p>
    <div v-else-if="preview" class="audio-scrape__preview">
      <h4 class="audio-scrape__subtitle">
        {{ t('audioScrapePreviewTitle' /* i18n: 写入预览 */) }}
      </h4>
      <p class="audio-scrape__release">
        <strong>{{ preview.release.title }}</strong>
        <span>
          {{ preview.release.artistCredit || t('audioUnknownArtist' /* i18n: 未知艺术家 */) }}
          · {{ preview.release.releaseDate || t('audioUnknownDate' /* i18n: 未知发行日期 */) }}
        </span>
      </p>
      <p class="sm-hint">
        {{
          t(
            'audioScrapeMatchSummary' /* i18n: 候选曲目 {total} 首，可匹配本地 {matched} 首；未匹配的本地曲目保持不动。 */,
            { total: candidateTrackCount, matched: matchedCount },
          )
        }}
      </p>
      <ul class="audio-scrape__mappings">
        <li
          v-for="row in mappingRows"
          :key="row.resourceId"
          class="audio-scrape__mapping"
          :class="{ 'audio-scrape__mapping--unmatched': !row.matched }"
        >
          <span class="audio-scrape__mapping-local">{{ row.localTitle }}</span>
          <span aria-hidden="true">→</span>
          <span class="audio-scrape__mapping-remote">
            {{ row.candidateTitle ?? '—' }}
          </span>
          <span class="audio-scrape__mapping-way">
            {{
              row.matched
                ? matchLabel(row.matchBy)
                : t('audioScrapeSkipped' /* i18n: 未匹配，不会写入 */)
            }}
          </span>
        </li>
      </ul>
      <n-button
        size="small"
        type="primary"
        :loading="confirming"
        :disabled="previewing || confirming"
        @click="applyConfirmed"
      >
        {{
          confirming
            ? t('audioScrapeConfirming' /* i18n: 正在写入… */)
            : t('audioScrapeConfirm' /* i18n: 确认补全缺失字段 */)
        }}
      </n-button>
    </div>
  </section>
</template>

<style scoped lang="less">
.audio-scrape {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-3);
}
.audio-scrape__title,
.audio-scrape__subtitle {
  margin: 0 0 4px;
  font-size: var(--sm-font-md);
}
.audio-scrape__search {
  display: flex;
  gap: var(--sm-space-2);
}
.audio-scrape__search :deep(.n-input) {
  flex: 1;
}
.audio-scrape__success {
  margin: 0;
  color: var(--sm-color-success);
  font-size: var(--sm-font-sm);
}
.audio-scrape__candidates {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
}
.audio-scrape__candidate {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  width: 100%;
  padding: var(--sm-space-2) var(--sm-space-3);
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}
.audio-scrape__candidate:hover,
.audio-scrape__candidate--active {
  border-color: var(--sm-color-primary);
  background: var(--sm-color-bg-muted);
}
.audio-scrape__candidate-title {
  font-weight: 600;
}
.audio-scrape__candidate-meta {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.audio-scrape__preview {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sm-space-2);
  padding: var(--sm-space-3);
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-muted);
}
.audio-scrape__release {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sm-space-2);
  margin: 0;
}
.audio-scrape__release span {
  color: var(--sm-color-text-muted);
}
.audio-scrape__mappings {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
  width: 100%;
  margin: 0;
  padding: 0;
  list-style: none;
}
.audio-scrape__mapping {
  display: grid;
  grid-template-columns: minmax(100px, 1fr) auto minmax(100px, 1fr) auto;
  align-items: center;
  gap: var(--sm-space-2);
  font-size: var(--sm-font-sm);
}
.audio-scrape__mapping-local,
.audio-scrape__mapping-remote {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.audio-scrape__mapping-way {
  color: var(--sm-color-primary);
  font-size: var(--sm-font-xs);
}
.audio-scrape__mapping--unmatched {
  color: var(--sm-color-text-muted);
}
.audio-scrape__mapping--unmatched .audio-scrape__mapping-way {
  color: inherit;
}
</style>
