<script setup lang="ts">
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput } from 'naive-ui'
import { useAudioArtistScrape } from '@/hooks/useAudioMetadataScrape'
import type { AudioArtistDetail } from '@/domain/audioOrganization'

const props = defineProps<{ artist: AudioArtistDetail }>()
const emit = defineEmits<{ updated: [artist: AudioArtistDetail] }>()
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
  reset,
  search,
  selectCandidate,
  confirm: confirmPreview,
} = useAudioArtistScrape()

watch(
  () => props.artist.id,
  () => {
    reset()
    query.value = ''
    searched.value = false
  },
)

async function runSearch(): Promise<void> {
  searched.value = true
  await search(props.artist.id, query.value)
}

async function choose(mbid: string): Promise<void> {
  await selectCandidate(props.artist.id, mbid)
}

async function applyConfirmed(): Promise<void> {
  const updated = await confirmPreview(props.artist.id)
  if (updated) emit('updated', updated)
}
</script>

<template>
  <section class="sm-panel audio-artist-scrape">
    <div>
      <h3 class="audio-artist-scrape__title">
        {{ t('audioArtistScrapeTitle' /* i18n: MusicBrainz 艺术家匹配 */) }}
      </h3>
      <p class="sm-hint">
        {{
          t(
            'audioArtistScrapeHint' /* i18n: 搜索并选择候选预览，确认后只补缺失的 MBID 与排序名，不改已有名称。 */,
          )
        }}
      </p>
    </div>
    <div class="audio-artist-scrape__search">
      <n-input
        v-model:value="query"
        size="small"
        clearable
        :disabled="searching || confirming"
        :placeholder="t('audioArtistScrapeQueryPlaceholder' /* i18n: 留空时按当前艺术家名称搜索 */)"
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
    <p v-if="confirmed" class="audio-artist-scrape__success">
      {{ t('audioArtistScrapeConfirmed' /* i18n: 已确认并补全艺术家信息，资料已刷新。 */) }}
    </p>
    <p v-else-if="searching" class="sm-hint">
      {{ t('audioScrapeSearching' /* i18n: 正在搜索候选… */) }}
    </p>
    <p v-else-if="searched && !candidates.length" class="sm-hint">
      {{
        t(
          'audioArtistScrapeNoCandidates' /* i18n: 没有找到艺术家候选。可尝试填写更精确的艺术家名称后重新搜索。 */,
        )
      }}
    </p>
    <div v-if="candidates.length" class="audio-artist-scrape__candidates">
      <p v-if="!selectedMbid" class="sm-hint">
        {{ t('audioArtistScrapeChoose' /* i18n: 选择一个候选查看艺术家资料预览。 */) }}
      </p>
      <button
        v-for="candidate in candidates"
        :key="candidate.mbid"
        type="button"
        class="audio-artist-scrape__candidate"
        :class="{ 'audio-artist-scrape__candidate--active': selectedMbid === candidate.mbid }"
        :disabled="previewing || confirming"
        @click="choose(candidate.mbid)"
      >
        <span class="audio-artist-scrape__candidate-title">{{ candidate.name }}</span>
        <span class="audio-artist-scrape__candidate-meta">
          {{ candidate.type || '—' }} · {{ candidate.country || '—' }} ·
          {{ candidate.disambiguation || '—' }}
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
    <div v-else-if="preview" class="audio-artist-scrape__preview">
      <h4 class="audio-artist-scrape__subtitle">
        {{ t('audioScrapePreviewTitle' /* i18n: 写入预览 */) }}
      </h4>
      <div class="audio-artist-scrape__compare">
        <div class="audio-artist-scrape__column">
          <span class="audio-artist-scrape__label">
            {{ t('audioArtistScrapeCurrent' /* i18n: 当前艺术家 */) }}
          </span>
          <strong>{{ preview.artist.name }}</strong>
          <span>{{ preview.artist.sortName || '—' }}</span>
          <span>{{ preview.artist.mbid || '—' }}</span>
        </div>
        <div class="audio-artist-scrape__column">
          <span class="audio-artist-scrape__label">
            {{ t('audioArtistScrapeCandidate' /* i18n: 候选艺术家 */) }}
          </span>
          <strong>{{ preview.candidate.name }}</strong>
          <span>{{ preview.candidate.sortName || '—' }}</span>
          <span>{{ preview.candidate.mbid }}</span>
          <span>
            {{ t('audioArtistScrapeType' /* i18n: 类型 */) }}：
            {{ preview.candidate.type || '—' }} ·
            {{ t('audioArtistScrapeCountry' /* i18n: 国家/地区 */) }}：
            {{ preview.candidate.country || '—' }}
          </span>
          <span v-if="preview.candidate.disambiguation">
            {{ preview.candidate.disambiguation }}
          </span>
          <span v-if="preview.candidate.aliases?.length">
            {{ t('audioArtistScrapeAliases' /* i18n: 别名 */) }}：
            {{ preview.candidate.aliases.join(' / ') }}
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
            : t('audioArtistScrapeConfirm' /* i18n: 确认补全艺术家信息 */)
        }}
      </n-button>
    </div>
  </section>
</template>

<style scoped lang="less">
.audio-artist-scrape {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-3);
}
.audio-artist-scrape__title,
.audio-artist-scrape__subtitle {
  margin: 0 0 4px;
  font-size: var(--sm-font-md);
}
.audio-artist-scrape__search {
  display: flex;
  gap: var(--sm-space-2);
}
.audio-artist-scrape__search :deep(.n-input) {
  flex: 1;
}
.audio-artist-scrape__success {
  margin: 0;
  color: var(--sm-color-success);
  font-size: var(--sm-font-sm);
}
.audio-artist-scrape__candidates {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
}
.audio-artist-scrape__candidate {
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
.audio-artist-scrape__candidate:hover,
.audio-artist-scrape__candidate--active {
  border-color: var(--sm-color-primary);
  background: var(--sm-color-bg-muted);
}
.audio-artist-scrape__candidate-title {
  font-weight: 600;
}
.audio-artist-scrape__candidate-meta {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.audio-artist-scrape__preview {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sm-space-2);
  padding: var(--sm-space-3);
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-muted);
}
.audio-artist-scrape__compare {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--sm-space-3);
  width: 100%;
}
.audio-artist-scrape__column {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  font-size: var(--sm-font-sm);
  overflow-wrap: anywhere;
}
.audio-artist-scrape__label {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}
</style>
