<template>
  <div
    v-show="player.visible"
    ref="overlayRef"
    class="audio-player-overlay"
    role="dialog"
    aria-modal="true"
  >
    <div class="audio-player-overlay__panel">
      <h2 v-if="current?.title" class="audio-player-overlay__title">
        {{ current.title }}
      </h2>
      <div v-if="lyricLines.length" ref="lyricsRef" class="audio-player-overlay__lyrics">
        <button
          v-for="(line, index) in lyricLines"
          :key="`${line.time}-${index}`"
          type="button"
          class="audio-player-overlay__lyric"
          :class="{ 'is-active': index === activeIndex }"
          @click="seekTo(line.time + lyricOffset)"
        >
          {{ line.text }}
        </button>
      </div>
      <div
        v-if="lyricPlainText"
        class="audio-player-overlay__lyrics audio-player-overlay__lyrics--plain"
      >
        <p class="audio-player-overlay__plain">{{ lyricPlainText }}</p>
      </div>
      <div v-if="lyricLines.length" class="audio-player-overlay__offset">
        <span class="audio-player-overlay__offset-label">{{
          t('lyricOffset' /* i18n: 歌词偏移 */)
        }}</span>
        <n-button size="tiny" quaternary @click="shiftOffset(-0.5)">-0.5s</n-button>
        <span class="audio-player-overlay__offset-value">{{ offsetLabel }}</span>
        <n-button size="tiny" quaternary @click="shiftOffset(0.5)">+0.5s</n-button>
        <n-button size="tiny" quaternary :disabled="!lyricOffset" @click="resetOffset">
          {{ t('lyricOffsetReset' /* i18n: 重置 */) }}
        </n-button>
        <span v-if="lyricSource === 'embedded'" class="audio-player-overlay__source">{{
          t('embeddedLyrics' /* i18n: 内嵌歌词 */)
        }}</span>
      </div>
      <input
        class="audio-player-overlay__progress"
        type="range"
        min="0"
        max="1000"
        :value="progress"
        @input="onSeek"
      />
      <div class="audio-player-overlay__row">
        <n-button
          size="small"
          circle
          quaternary
          :disabled="!player.hasPrev"
          :aria-label="t('previousTrack' /* i18n: 上一首 */)"
          @click="player.prev"
        >
          <template #icon>
            <n-icon :size="20">
              <Icon icon="mdi:skip-previous" />
            </n-icon>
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
            <n-icon :size="20">
              <Icon :icon="playing ? 'mdi:pause' : 'mdi:play'" />
            </n-icon>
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
            <n-icon :size="20">
              <Icon icon="mdi:skip-next" />
            </n-icon>
          </template>
        </n-button>
        <n-button
          size="small"
          circle
          quaternary
          :aria-label="loopLabel"
          :type="player.loopMode === 'off' ? 'default' : 'primary'"
          @click="player.cycleLoop"
        >
          <template #icon>
            <n-icon :size="20">
              <Icon :icon="loopIcon" />
            </n-icon>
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
            <n-icon :size="20">
              <Icon icon="mdi:shuffle" />
            </n-icon>
          </template>
        </n-button>
        <div class="audio-player-overlay__row-volume">
          <n-icon :size="18">
            <Icon icon="mdi:volume-high" />
          </n-icon>
          <input type="range" min="0" max="100" :value="volume" @input="onVolume" />
        </div>
      </div>
    </div>
    <n-button
      class="audio-player-overlay__close"
      size="small"
      circle
      :aria-label="t('close' /* i18n: 关闭 */)"
      @click="close"
    >
      <template #icon>
        <n-icon :size="16">
          <Icon icon="mdi:close" />
        </n-icon>
      </template>
    </n-button>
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
import { useFocusTrap } from '@/hooks/useFocusTrap'
import { useLyrics } from '@/hooks/useLyrics'
import { useOverlayEscape } from '@/hooks/useOverlayEscape'
import { usePlayerResource } from '@/hooks/usePlayerResource'

const player = useAudioPlayerStore()
const overlayRef = ref<HTMLElement | null>(null)
const lyricsRef = ref<HTMLElement | null>(null)
const overlayVisible = computed(() => player.visible)
useFocusTrap(overlayRef, overlayVisible)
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
const volume = ref(80)
const lyricOffset = ref(0)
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

useOverlayEscape(overlayVisible, close, { allowInTypingTarget: true })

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
  saveProgress(true)
  unload()
})
</script>

<style scoped lang="less">
.audio-player-overlay {
  position: absolute;
  inset: 0;
  z-index: var(--sm-z-overlay);
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(17, 17, 17, 0.72);
}

.audio-player-overlay__panel {
  width: min(480px, 90%);
  padding: 20px;
  border-radius: 8px;
  background: #1f2937;
  color: #f9fafb;
}

.audio-player-overlay__title {
  margin: 0 0 12px;
  overflow: hidden;
  font-size: var(--sm-font-lg);
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.audio-player-overlay__offset {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}

.audio-player-overlay__source {
  margin-left: auto;
  padding: 0 6px;
  border-radius: 999px;
  background: var(--sm-color-bg-muted);
}

.audio-player-overlay__offset-value {
  min-width: 40px;
  text-align: center;
  font-variant-numeric: tabular-nums;
}

.audio-player-overlay__lyrics {
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-height: 200px;
  margin-bottom: 12px;
  overflow-y: auto;
  scrollbar-width: thin;
}

.audio-player-overlay__plain {
  margin: 0;
  white-space: pre-wrap;
  font-size: var(--sm-font-sm);
  line-height: var(--sm-line-base);
  color: rgba(249, 250, 251, 0.85);
}

.audio-player-overlay__lyric {
  padding: 4px 8px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: rgba(249, 250, 251, 0.65);
  font-size: var(--sm-font-sm);
  text-align: left;
  cursor: pointer;
}

.audio-player-overlay__lyric:hover {
  color: rgba(249, 250, 251, 1);
  background: rgba(255, 255, 255, 0.06);
}

.audio-player-overlay__lyric.is-active {
  color: var(--sm-color-accent);
  font-weight: 600;
}

.audio-player-overlay__progress,
.audio-player-overlay__row input {
  width: 100%;
}

.audio-player-overlay__row {
  display: flex;
  gap: 12px;
  align-items: center;
  margin-top: 12px;
}

.audio-player-overlay__row-volume {
  display: flex;
  flex: 1;
  min-width: 0;
  gap: 8px;
  align-items: center;
}

.audio-player-overlay__row :deep(.n-button) {
  color: #f9fafb;
}

.audio-player-overlay__close {
  position: absolute;
  top: 12px;
  right: 12px;
  z-index: 21;
}
</style>
