<template>
  <div
    v-show="player.visible"
    class="audio-dock"
    role="region"
    :aria-label="t('audioPlayer' /* i18n: 音频播放器 */)"
  >
    <div class="audio-dock__bar">
      <div class="audio-dock__track">
        <span class="audio-dock__eyebrow">{{ t('nowPlaying' /* i18n: 正在播放 */) }}</span>
        <strong class="audio-dock__title" :title="current?.title">{{
          current?.title || '—'
        }}</strong>
      </div>
      <div class="audio-dock__controls">
        <n-button
          size="small"
          circle
          quaternary
          :disabled="!player.hasPrev"
          :aria-label="t('previousTrack' /* i18n: 上一首 */)"
          @click="player.prev"
        >
          <template #icon>
            <n-icon :size="20"><Icon icon="mdi:skip-previous" /></n-icon>
          </template>
        </n-button>
        <n-button
          size="small"
          circle
          quaternary
          :aria-label="playing ? t('pause' /* i18n: 暂停 */) : t('play' /* i18n: 播放 */)"
          @click="togglePlay"
        >
          <template #icon>
            <n-icon :size="22"><Icon :icon="playing ? 'mdi:pause' : 'mdi:play'" /></n-icon>
          </template>
        </n-button>
        <n-button
          size="small"
          circle
          quaternary
          :disabled="!player.hasNext"
          :aria-label="t('nextTrack' /* i18n: 下一首 */)"
          @click="player.next"
        >
          <template #icon>
            <n-icon :size="20"><Icon icon="mdi:skip-next" /></n-icon>
          </template>
        </n-button>
      </div>
      <div class="audio-dock__timeline">
        <span class="audio-dock__time">{{ formatTime(currentSeconds) }}</span>
        <input
          class="audio-dock__progress"
          type="range"
          min="0"
          max="1000"
          :value="progress"
          :style="{ '--audio-progress': `${progress / 10}%` }"
          :aria-label="t('playbackProgress' /* i18n: 播放进度 */)"
          @input="onSeek"
        />
        <span class="audio-dock__time">{{ formatTime(durationSeconds) }}</span>
      </div>
      <div class="audio-dock__actions">
        <n-button
          size="small"
          circle
          quaternary
          :aria-label="loopLabel"
          :type="player.loopMode === 'off' ? 'default' : 'primary'"
          @click="player.cycleLoop"
        >
          <template #icon>
            <n-icon :size="18"><Icon :icon="loopIcon" /></n-icon>
          </template>
        </n-button>
        <n-button
          size="small"
          circle
          quaternary
          :aria-label="t('shufflePlayback' /* i18n: 随机播放 */)"
          :type="player.shuffle ? 'primary' : 'default'"
          @click="player.toggleShuffle"
        >
          <template #icon>
            <n-icon :size="18"><Icon icon="mdi:shuffle" /></n-icon>
          </template>
        </n-button>
        <div class="audio-dock__volume">
          <n-icon :size="18"><Icon icon="mdi:volume-high" /></n-icon>
          <input
            type="range"
            min="0"
            max="100"
            :value="volume"
            :aria-label="t('volume' /* i18n: 音量 */)"
            @input="onVolume"
          />
        </div>
        <n-button
          size="small"
          secondary
          :type="lyricsOpen ? 'primary' : 'default'"
          :aria-expanded="lyricsOpen"
          @click="toggleLyrics"
        >
          {{ t('lyrics' /* i18n: 歌词 */) }}
        </n-button>
        <n-button
          size="small"
          circle
          quaternary
          :aria-label="t('close' /* i18n: 关闭 */)"
          @click="close"
        >
          <template #icon>
            <n-icon :size="16"><Icon icon="mdi:close" /></n-icon>
          </template>
        </n-button>
      </div>
    </div>

    <aside v-if="lyricsOpen" class="audio-lyrics-panel" :aria-label="t('lyrics' /* i18n: 歌词 */)">
      <header class="audio-lyrics-panel__head">
        <div class="audio-lyrics-panel__heading">
          <span class="audio-dock__eyebrow">{{ t('lyrics' /* i18n: 歌词 */) }}</span>
          <strong class="audio-lyrics-panel__title" :title="current?.title">
            {{ current?.title || '—' }}
          </strong>
        </div>
        <n-button
          size="small"
          circle
          quaternary
          :aria-label="t('closeLyrics' /* i18n: 关闭歌词 */)"
          @click="lyricsOpen = false"
        >
          <template #icon>
            <n-icon :size="16"><Icon icon="mdi:close" /></n-icon>
          </template>
        </n-button>
      </header>
      <div v-if="lyricLines.length" ref="lyricsRef" class="audio-lyrics-panel__lines">
        <button
          v-for="(line, index) in lyricLines"
          :key="`${line.time}-${index}`"
          type="button"
          class="audio-lyrics-panel__line"
          :class="{ 'is-active': index === activeIndex }"
          @click="seekTo(line.time + lyricOffset)"
        >
          {{ line.text }}
        </button>
      </div>
      <div v-else-if="lyricPlainText" class="audio-lyrics-panel__plain">
        <p>{{ lyricPlainText }}</p>
      </div>
      <p v-else class="audio-lyrics-panel__empty">{{ t('noLyrics' /* i18n: 暂无歌词 */) }}</p>
      <footer v-if="lyricLines.length" class="audio-lyrics-panel__offset">
        <span>{{ t('lyricOffset' /* i18n: 歌词偏移 */) }}</span>
        <n-button size="tiny" quaternary @click="shiftOffset(-0.5)">-0.5s</n-button>
        <span class="audio-dock__time">{{ offsetLabel }}</span>
        <n-button size="tiny" quaternary @click="shiftOffset(0.5)">+0.5s</n-button>
        <n-button size="tiny" quaternary :disabled="!lyricOffset" @click="resetOffset">
          {{ t('lyricOffsetReset' /* i18n: 重置 */) }}
        </n-button>
        <span v-if="lyricSource === 'embedded'" class="audio-lyrics-panel__source">
          {{ t('embeddedLyrics' /* i18n: 内嵌歌词 */) }}
        </span>
      </footer>
    </aside>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { NButton, NIcon } from 'naive-ui'
import { Icon } from '@iconify/vue'
import { Howl } from 'howler'
import { useAudioPlayerStore } from '@/application/stores/audioPlayer'
import { activeLyricIndex } from '@/domain/lyrics'
import { MIN_RECORD_SECONDS, PROGRESS_REPORT_INTERVAL_SECONDS } from '@/domain/progress'
import { usePlaybackProgress } from '@/hooks/usePlaybackProgress'
import { useLyrics } from '@/hooks/useLyrics'
import { usePlayerResource } from '@/hooks/usePlayerResource'

const player = useAudioPlayerStore()
const lyricsRef = ref<HTMLElement | null>(null)
const overlayVisible = computed(() => player.visible)
const lyricsOpen = ref(false)
const { src, current, primaryFile } = usePlayerResource(
  () => player.currentId,
  () => player.visible,
)
const { getPlaybackProgress, putPlaybackProgress } = usePlaybackProgress()
const {
  lines: lyricLines,
  plainText: lyricPlainText,
  source: lyricSource,
} = useLyrics(
  () => player.currentId,
  () => player.visible,
)
const playing = ref(false)
const progress = ref(0)
const currentSeconds = ref(0)
const durationSeconds = ref(0)
const volume = ref(80)
const lyricOffset = ref(0)
function formatTime(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds <= 0) return '0:00'
  const total = Math.floor(seconds)
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`
}
function toggleLyrics(): void {
  lyricsOpen.value = !lyricsOpen.value
}
const offsetLabel = computed(
  () => `${lyricOffset.value > 0 ? '+' : ''}${lyricOffset.value.toFixed(1)}s`,
)
const activeIndex = computed(() =>
  activeLyricIndex(lyricLines.value, currentSeconds.value - lyricOffset.value),
)
watch(
  () => player.currentId,
  (id) => {
    lyricOffset.value = Number(localStorage.getItem(`lyrics-offset:${id ?? 0}`) ?? 0) || 0
  },
  { immediate: true },
)
function shiftOffset(delta: number): void {
  const id = player.currentId ?? 0
  lyricOffset.value = Math.round((lyricOffset.value + delta) * 10) / 10
  localStorage.setItem(`lyrics-offset:${id}`, String(lyricOffset.value))
}
function resetOffset(): void {
  const id = player.currentId ?? 0
  lyricOffset.value = 0
  localStorage.removeItem(`lyrics-offset:${id}`)
}
const loopLabel = computed(() =>
  player.loopMode === 'off'
    ? t('loopOff' /* i18n: 循环关闭 */)
    : player.loopMode === 'all'
      ? t('loopAll' /* i18n: 列表循环 */)
      : t('loopOne' /* i18n: 单曲循环 */),
)
const loopIcon = computed(() => (player.loopMode === 'one' ? 'mdi:repeat-once' : 'mdi:repeat'))
let howl: Howl | null = null
let timer: number | null = null
let activeResourceId: number | null = null
let activeFileId: number | null = null
let lastSavedPosition = 0
let loadGeneration = 0

function saveProgress(force = false): void {
  if (!howl || activeResourceId == null || activeFileId == null) return
  if (!howl.playing() && !force) return
  const position = howl.seek() as number
  const duration = howl.duration()
  if (!Number.isFinite(position) || position < 0) return
  if (position < MIN_RECORD_SECONDS) return
  if (!force && position - lastSavedPosition < PROGRESS_REPORT_INTERVAL_SECONDS) return
  lastSavedPosition = position
  void putPlaybackProgress(activeResourceId, {
    fileId: activeFileId,
    position,
    duration: Number.isFinite(duration) && duration > 0 ? duration : null,
  }).catch(() => undefined)
}

function markCompleted(): void {
  if (activeResourceId == null || activeFileId == null) return
  const duration = howl?.duration() ?? 0
  if (!Number.isFinite(duration) || duration <= 0) return
  lastSavedPosition = duration
  void putPlaybackProgress(activeResourceId, {
    fileId: activeFileId,
    position: duration,
    duration,
  }).catch(() => undefined)
}

function seekBy(delta: number): void {
  if (!howl) return
  const duration = howl.duration()
  if (duration <= 0) return
  const next = Math.min(Math.max((howl.seek() as number) + delta, 0), duration)
  howl.seek(next)
}

function syncMediaSession(): void {
  if (!('mediaSession' in navigator)) return
  const session = navigator.mediaSession
  if (!player.visible || !current.value) {
    session.metadata = null
    session.playbackState = 'none'
    return
  }
  session.metadata = new MediaMetadata({ title: current.value.title })
  session.setActionHandler('play', () => {
    howl?.play()
    playing.value = true
  })
  session.setActionHandler('pause', () => {
    howl?.pause()
    playing.value = false
    saveProgress(true)
  })
  session.setActionHandler('previoustrack', () => player.prev())
  session.setActionHandler('nexttrack', () => void player.nextAuto())
  session.setActionHandler('seekbackward', () => seekBy(-10))
  session.setActionHandler('seekforward', () => seekBy(10))
  session.playbackState = playing.value ? 'playing' : 'paused'
}

function stopTimer(): void {
  if (timer != null) {
    window.clearInterval(timer)
    timer = null
  }
}

function unload(): void {
  stopTimer()
  howl?.unload()
  howl = null
  playing.value = false
  progress.value = 0
  currentSeconds.value = 0
  durationSeconds.value = 0
  activeResourceId = null
  activeFileId = null
  lastSavedPosition = 0
}

async function load(): Promise<void> {
  saveProgress(true)
  unload()
  if (!src.value) return
  const resourceId = player.currentId
  const fileId = primaryFile.value?.id
  if (resourceId == null || fileId == null) return
  const generation = ++loadGeneration
  activeResourceId = resourceId
  activeFileId = fileId
  let resumeAt = 0
  try {
    const saved = await getPlaybackProgress(resourceId, fileId)
    if (saved && !saved.completed && saved.position >= 1) resumeAt = saved.position
  } catch {
    resumeAt = 0
  }
  if (generation !== loadGeneration || !src.value) return
  lastSavedPosition = resumeAt
  howl = new Howl({
    src: [src.value],
    html5: true,
    volume: volume.value / 100,
    onload: () => {
      if (resumeAt > 0) {
        howl?.seek(resumeAt)
        currentSeconds.value = resumeAt
        const duration = howl?.duration() ?? 0
        if (duration > 0) progress.value = Math.round((resumeAt / duration) * 1000)
      }
    },
    onplay: () => {
      playing.value = true
    },
    onend: () => {
      if (player.loopMode === 'one') {
        markCompleted()
        howl?.seek(0)
        howl?.play()
        playing.value = true
        return
      }
      markCompleted()
      playing.value = false
      void player.nextAuto()
    },
  })
  howl.play()
  playing.value = true
  timer = window.setInterval(() => {
    if (!howl) return
    const seconds = howl.seek() as number
    currentSeconds.value = seconds
    const duration = howl.duration()
    durationSeconds.value = Number.isFinite(duration) && duration > 0 ? duration : 0
    if (duration > 0) progress.value = Math.round((seconds / duration) * 1000)
    saveProgress()
  }, 1000)
}

function togglePlay(): void {
  if (!howl) return
  if (howl.playing()) {
    howl.pause()
    playing.value = false
    saveProgress(true)
  } else {
    howl.play()
    playing.value = true
  }
}

function onSeek(event: Event): void {
  const value = Number((event.target as HTMLInputElement).value)
  progress.value = value
  if (!howl) return
  const duration = howl.duration()
  if (duration > 0) {
    const seconds = (value / 1000) * duration
    howl.seek(seconds)
    currentSeconds.value = seconds
  }
}

function seekTo(seconds: number): void {
  if (!howl) return
  howl.seek(seconds)
  currentSeconds.value = seconds
  const duration = howl.duration()
  if (duration > 0) progress.value = Math.round((seconds / duration) * 1000)
}

function onVolume(event: Event): void {
  volume.value = Number((event.target as HTMLInputElement).value)
  howl?.volume(volume.value / 100)
}

function close(): void {
  saveProgress(true)
  unload()
  player.close()
}

watch(
  () => player.currentId,
  (id, previous) => {
    if (id !== previous) saveProgress(true)
  },
)

watch(src, (value) => {
  if (value) void load()
  else unload()
})

watch(activeIndex, async (index) => {
  if (index < 0) return
  await nextTick()
  lyricsRef.value?.querySelector('.is-active')?.scrollIntoView({ block: 'center' })
})

watch(
  () => player.visible,
  (visible) => {
    document.body.classList.toggle('audio-dock-open', visible)
    if (!visible) lyricsOpen.value = false
  },
  { immediate: true },
)

watch(
  () => [player.visible, current.value?.id] as const,
  () => syncMediaSession(),
  { immediate: true },
)

watch(playing, () => {
  if ('mediaSession' in navigator && player.visible) {
    navigator.mediaSession.playbackState = playing.value ? 'playing' : 'paused'
  }
})

onUnmounted(() => {
  document.body.classList.remove('audio-dock-open')
  saveProgress(true)
  unload()
})
</script>

<style scoped lang="less">
.audio-dock {
  position: fixed;
  right: 0;
  bottom: 0;
  left: 0;
  z-index: var(--sm-z-overlay);
  color: var(--sm-reader-dark-text);
  background: var(--sm-reader-dark-bg);
  border-top: 1px solid rgba(255, 255, 255, 0.12);
  box-shadow: 0 -8px 24px rgba(0, 0, 0, 0.22);
}

.audio-dock__bar {
  display: grid;
  grid-template-columns: minmax(110px, 1fr) auto minmax(210px, 2fr) auto;
  gap: 16px;
  align-items: center;
  min-height: 76px;
  padding: 10px 20px;
}

.audio-dock__track,
.audio-lyrics-panel__heading {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.audio-dock__eyebrow {
  color: rgba(249, 250, 251, 0.56);
  font-size: var(--sm-font-xs);
  letter-spacing: 0.04em;
}

.audio-dock__title,
.audio-lyrics-panel__title {
  overflow: hidden;
  font-size: var(--sm-font-md);
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.audio-dock__controls,
.audio-dock__actions,
.audio-dock__timeline,
.audio-dock__volume {
  display: flex;
  align-items: center;
}

.audio-dock__controls {
  gap: 4px;
}

.audio-dock__timeline {
  gap: 8px;
  min-width: 0;
  font-variant-numeric: tabular-nums;
}

.audio-dock__time {
  flex-shrink: 0;
  min-width: 36px;
  color: rgba(249, 250, 251, 0.7);
  font-size: var(--sm-font-xs);
  text-align: center;
}

.audio-dock__progress {
  flex: 1;
  min-width: 0;
  accent-color: var(--sm-color-accent);
}

.audio-dock__actions {
  gap: 4px;
}

.audio-dock__volume {
  gap: 4px;
  width: 104px;
}

.audio-dock__volume input {
  flex: 1;
  min-width: 0;
  accent-color: var(--sm-color-accent);
}

.audio-dock__actions :deep(.n-button) {
  color: var(--sm-reader-dark-text);
}

.audio-lyrics-panel {
  position: fixed;
  top: 72px;
  right: 16px;
  bottom: 96px;
  z-index: calc(var(--sm-z-overlay) + 1);
  display: flex;
  flex-direction: column;
  width: min(420px, calc(100vw - 32px));
  padding: 18px;
  color: var(--sm-reader-dark-text);
  background: var(--sm-reader-dark-panel);
  border-radius: 12px;
  box-shadow: 0 16px 48px rgba(0, 0, 0, 0.4);
}

.audio-lyrics-panel__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 12px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.audio-lyrics-panel__lines {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;
  min-height: 0;
  padding: 12px 0;
  overflow-y: auto;
  scrollbar-width: thin;
}

.audio-lyrics-panel__line {
  padding: 8px 10px;
  color: rgba(249, 250, 251, 0.6);
  font-size: var(--sm-font-md);
  line-height: 1.6;
  text-align: left;
  cursor: pointer;
  background: transparent;
  border: 0;
  border-radius: 6px;
}

.audio-lyrics-panel__line:hover {
  color: var(--sm-color-on-media);
  background: rgba(255, 255, 255, 0.06);
}

.audio-lyrics-panel__line.is-active {
  color: var(--sm-color-accent);
  font-size: var(--sm-font-lg);
  font-weight: 600;
}

.audio-lyrics-panel__plain {
  flex: 1;
  min-height: 0;
  padding: 12px 0;
  overflow-y: auto;
  white-space: pre-wrap;
}

.audio-lyrics-panel__plain p {
  margin: 0;
  color: rgba(249, 250, 251, 0.82);
  font-size: var(--sm-font-sm);
  line-height: 1.7;
}

.audio-lyrics-panel__empty {
  flex: 1;
  margin: 0;
  padding: 24px 0;
  color: rgba(249, 250, 251, 0.56);
  font-size: var(--sm-font-sm);
  text-align: center;
}

.audio-lyrics-panel__offset {
  display: flex;
  align-items: center;
  gap: 6px;
  padding-top: 10px;
  color: rgba(249, 250, 251, 0.7);
  font-size: var(--sm-font-xs);
  border-top: 1px solid rgba(255, 255, 255, 0.1);
}

.audio-lyrics-panel__source {
  margin-left: auto;
  padding: 0 6px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.1);
}

:global(body.audio-dock-open .app-shell__body) {
  padding-bottom: 76px;
}

@media (max-width: 1120px) {
  .audio-dock__bar {
    grid-template-columns: minmax(0, 1fr) auto auto;
  }

  .audio-dock__timeline {
    grid-column: 1 / -1;
    grid-row: 2;
  }

  .audio-dock__bar {
    row-gap: 4px;
  }

  .audio-dock__volume {
    display: none;
  }

  :global(body.audio-dock-open .app-shell__body) {
    padding-bottom: 104px;
  }
}
</style>
