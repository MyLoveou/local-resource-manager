<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NModal } from 'naive-ui'
import { useAudioRecordingScrape } from '@/hooks/useAudioMetadataScrape'
import {
  audioArtistNames,
  audioTrackPosition,
  type AudioAlbumTrack,
} from '@/domain/audioOrganization'

const props = defineProps<{ show: boolean; track: AudioAlbumTrack | null }>()
const emit = defineEmits<{ 'update:show': [value: boolean]; updated: [] }>()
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
  reset,
  search,
  selectCandidate,
  confirm: confirmPreview,
} = useAudioRecordingScrape()

const releaseSummary = computed(() => {
  const releases = preview.value?.candidate.releases ?? []
  return releases
    .slice(0, 3)
    .map((release) => `${release.title}${release.releaseDate ? ` (${release.releaseDate})` : ''}`)
    .join(' / ')
})

watch(
  () => [props.show, props.track?.resourceId] as const,
  ([show]) => {
    if (!show) return
    reset()
    query.value = ''
    searched.value = false
  },
  { immediate: true },
)

function onShowChange(value: boolean): void {
  emit('update:show', value)
}

async function runSearch(): Promise<void> {
  if (!props.track) return
  searched.value = true
  await search(props.track.resourceId, query.value)
}

async function choose(mbid: string): Promise<void> {
  if (!props.track) return
  await selectCandidate(props.track.resourceId, mbid)
}

async function applyConfirmed(): Promise<void> {
  if (!props.track) return
  const updated = await confirmPreview(props.track.resourceId)
  if (!updated) return
  emit('updated')
  emit('update:show', false)
}
</script>

<template>
  <n-modal
    :show="show"
    preset="card"
    class="sm-dialog--md"
    :title="t('audioTrackScrapeTitle' /* i18n: 曲目元数据 */)"
    @update:show="onShowChange"
  >
    <div v-if="track" class="audio-track-scrape">
      <p class="sm-hint">
        {{
          t(
            'audioTrackScrapeHint' /* i18n: 搜索并选择候选预览，确认后只补缺失的录音信息；已有手工标题、曲位与艺术家保持不变。 */,
          )
        }}
      </p>
      <div class="audio-track-scrape__search">
        <n-input
          v-model:value="query"
          size="small"
          clearable
          :disabled="searching || confirming"
          :placeholder="
            t('audioTrackScrapeQueryPlaceholder' /* i18n: 留空时按当前曲名与艺术家搜索 */)
          "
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
      <p v-if="searching" class="sm-hint">
        {{ t('audioScrapeSearching' /* i18n: 正在搜索候选… */) }}
      </p>
      <p v-else-if="searched && !candidates.length" class="sm-hint">
        {{
          t(
            'audioTrackScrapeNoCandidates' /* i18n: 没有找到录音候选。可尝试填写更精确的曲名或艺术家后重新搜索。 */,
          )
        }}
      </p>
      <div v-if="candidates.length" class="audio-track-scrape__candidates">
        <p v-if="!selectedMbid" class="sm-hint">
          {{ t('audioTrackScrapeChoose' /* i18n: 选择一个候选查看录音资料预览。 */) }}
        </p>
        <button
          v-for="candidate in candidates"
          :key="candidate.mbid"
          type="button"
          class="audio-track-scrape__candidate"
          :class="{ 'audio-track-scrape__candidate--active': selectedMbid === candidate.mbid }"
          :disabled="previewing || confirming"
          @click="choose(candidate.mbid)"
        >
          <span class="audio-track-scrape__candidate-title">{{ candidate.title }}</span>
          <span class="audio-track-scrape__candidate-meta">
            {{ candidate.artistCredit || '—' }} · {{ candidate.releaseTitle || '—' }} ·
            {{ candidate.releaseDate || '—' }}
            <template v-if="candidate.score != null">
              ·
              {{
                t('audioScore' /* i18n: 相关度 {score} */, { score: Math.round(candidate.score) })
              }}
            </template>
          </span>
        </button>
      </div>
      <p v-if="previewing" class="sm-hint">
        {{ t('audioScrapePreviewing' /* i18n: 正在读取候选详情… */) }}
      </p>
      <div v-else-if="preview" class="audio-track-scrape__preview">
        <h4>{{ t('audioScrapePreviewTitle' /* i18n: 写入预览 */) }}</h4>
        <div class="audio-track-scrape__compare">
          <div class="audio-track-scrape__column">
            <span class="audio-track-scrape__label">
              {{ t('audioTrackScrapeCurrent' /* i18n: 当前曲目 */) }}
            </span>
            <strong>{{ preview.track.title }}</strong>
            <span>{{ audioArtistNames(preview.track.artists) || '—' }}</span>
            <span>{{ audioTrackPosition(preview.track) }}</span>
            <span>{{ preview.track.recordingMbid || '—' }}</span>
          </div>
          <div class="audio-track-scrape__column">
            <span class="audio-track-scrape__label">
              {{ t('audioTrackScrapeCandidate' /* i18n: 候选录音 */) }}
            </span>
            <strong>{{ preview.candidate.title }}</strong>
            <span>{{ preview.candidate.artistCredit || '—' }}</span>
            <span>{{ audioTrackPosition(preview.candidate) }}</span>
            <span>{{ preview.candidate.mbid }}</span>
            <span v-if="releaseSummary">
              {{ t('audioTrackScrapeReleases' /* i18n: 所属发行 */) }}：{{ releaseSummary }}
            </span>
          </div>
        </div>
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
              : t('audioTrackScrapeConfirm' /* i18n: 确认补全曲目信息 */)
          }}
        </n-button>
      </div>
    </div>
    <template #footer>
      <div class="audio-track-scrape__footer">
        <n-button size="small" @click="onShowChange(false)">
          {{ t('cancel' /* i18n: 取消 */) }}
        </n-button>
      </div>
    </template>
  </n-modal>
</template>

<style scoped lang="less">
.audio-track-scrape {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-3);
}
.audio-track-scrape__search {
  display: flex;
  gap: var(--sm-space-2);
}
.audio-track-scrape__search :deep(.n-input) {
  flex: 1;
}
.audio-track-scrape__candidates {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
  max-height: 230px;
  overflow: auto;
}
.audio-track-scrape__candidate {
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
.audio-track-scrape__candidate:hover,
.audio-track-scrape__candidate--active {
  border-color: var(--sm-color-primary);
  background: var(--sm-color-bg-muted);
}
.audio-track-scrape__candidate-title {
  font-weight: 600;
}
.audio-track-scrape__candidate-meta {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.audio-track-scrape__preview {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sm-space-2);
  padding: var(--sm-space-3);
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-muted);
}
.audio-track-scrape__preview h4 {
  margin: 0;
  font-size: var(--sm-font-md);
}
.audio-track-scrape__compare {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--sm-space-3);
  width: 100%;
}
.audio-track-scrape__column {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  font-size: var(--sm-font-sm);
  overflow-wrap: anywhere;
}
.audio-track-scrape__label {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}
.audio-track-scrape__footer {
  display: flex;
  justify-content: flex-end;
}
</style>
