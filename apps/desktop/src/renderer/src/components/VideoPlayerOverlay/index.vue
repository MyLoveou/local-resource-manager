<template>
  <div
    v-show="player.visible"
    ref="overlayRef"
    class="video-player-overlay"
    role="dialog"
    aria-modal="true"
  >
    <div class="video-player-overlay__stage">
      <VideoPlayerHost
        v-if="player.visible && videoSrc && resumeReady"
        :key="player.seekSequence"
        :src="videoSrc"
        :start-position="startPosition"
        :tracks="tracks"
        :preferred-track-id="preferredTrackId"
        :audio-tracks="audioTracks"
        @progress="onProgress"
        @delete-track="onDeleteTrack"
      />
    </div>
    <div v-if="nowPlayingLabel" class="video-player-overlay__now">
      {{ nowPlayingLabel }}
    </div>
    <div v-if="episodes.length > 1" class="video-player-overlay__nav">
      <n-button
        size="tiny"
        circle
        quaternary
        :disabled="!previousEpisode"
        :aria-label="t('previousEpisode' /* i18n: 上一集 */)"
        @click="playEpisode(previousEpisode)"
      >
        ‹
      </n-button>
      <button
        type="button"
        class="video-player-overlay__auto"
        :class="{ 'is-on': autoNext }"
        :aria-pressed="autoNext"
        @click="autoNext = !autoNext"
      >
        {{ t('autoNext' /* i18n: 自动连播 */) }}
      </button>
      <n-button
        size="tiny"
        circle
        quaternary
        :disabled="!nextEpisode"
        :aria-label="t('nextEpisode' /* i18n: 下一集 */)"
        @click="playEpisode(nextEpisode)"
      >
        ›
      </n-button>
    </div>
    <n-button
      class="video-player-overlay__close"
      size="small"
      circle
      :aria-label="t('close' /* i18n: 关闭 */)"
      @click="close"
    >
      ×
    </n-button>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, onUnmounted, ref, watch } from 'vue'
import { NButton } from 'naive-ui'
import VideoPlayerHost from '@/components/VideoPlayer/index.vue'
import { useVideoPlayerStore } from '@/application/stores/videoPlayer'
import {
  getPlaybackProgress,
  putPlaybackProgress,
  resolveLibraryMediaUrl,
} from '@/infrastructure/http'
import { PROGRESS_REPORT_INTERVAL_SECONDS } from '@/domain/progress'
import { formatDuration as fmtDuration } from '@/domain/format'
import { detachSubtitle, getSubtitles } from '@/infrastructure/http/seriesAssets'
import { notify } from '@/application/notify'
import { useFocusTrap } from '@/hooks/useFocusTrap'
import { useOverlayEscape } from '@/hooks/useOverlayEscape'
import { usePlayerResource } from '@/hooks/usePlayerResource'
import { getAudioTracks, type AudioTrack } from '@/infrastructure/http/audio'
import type { SubtitleTrack } from '@/domain/subtitle'
const player = useVideoPlayerStore()
const overlayRef = ref<HTMLElement | null>(null)
const overlayVisible = computed(() => player.visible)
useFocusTrap(overlayRef, overlayVisible)
const { current, primaryFile } = usePlayerResource(
  () => player.currentId,
  () => player.visible,
)
const startPosition = ref(0)
/** 续播位置取到之前不渲染播放器，避免先从头播再跳回去。 */
const resumeReady = ref(false)
let lastReported = 0
let lastSnapshot: {
  position: number
  duration: number
} | null = null
const activeFile = computed(() => {
  if (player.currentId == null || !player.visible) return undefined
  const files = current.value?.files ?? []
  const picked =
    player.currentFileId == null
      ? undefined
      : files.find((item) => item.id === player.currentFileId)
  return picked ?? primaryFile.value
})
const videoSrc = computed(() => resolveLibraryMediaUrl(activeFile.value?.contentUrl ?? ''))

interface EpisodeEntry {
  fileId: number
  seasonNumber: number
  episodeNumber: number
  title: string
}

/** 当前资源的正片顺序；特典不参与自动连播。 */
const episodes = computed<EpisodeEntry[]>(() => {
  const list: EpisodeEntry[] = []
  for (const season of current.value?.seasons ?? []) {
    for (const episode of season.episodes ?? []) {
      list.push({
        fileId: episode.fileId,
        seasonNumber: season.seasonNumber,
        episodeNumber: episode.episodeNumber,
        title: episode.title ?? '',
      })
    }
  }
  return list.sort((a, b) => a.seasonNumber - b.seasonNumber || a.episodeNumber - b.episodeNumber)
})

const currentEpisodeIndex = computed(() => {
  const fileId = player.currentFileId ?? activeFile.value?.id
  if (fileId == null) return -1
  return episodes.value.findIndex((item) => item.fileId === fileId)
})
const previousEpisode = computed(() =>
  currentEpisodeIndex.value > 0 ? episodes.value[currentEpisodeIndex.value - 1] : undefined,
)
const nextEpisode = computed(() =>
  currentEpisodeIndex.value >= 0 && currentEpisodeIndex.value < episodes.value.length - 1
    ? episodes.value[currentEpisodeIndex.value + 1]
    : undefined,
)
const AUTO_NEXT_KEY = 'sm.player.autoNext'
const autoNext = ref(localStorage.getItem(AUTO_NEXT_KEY) !== '0')
watch(autoNext, (value) => localStorage.setItem(AUTO_NEXT_KEY, value ? '1' : '0'))

function playEpisode(entry: EpisodeEntry | undefined): void {
  const id = player.currentId
  if (!entry || id == null) return
  player.open(id, player.playlistIds, entry.fileId, { position: 0 })
}

/** 正在播放哪一集：集号 + 标题 + 时长，或特典标题 */
const nowPlayingLabel = computed(() => {
  const row = current.value
  const fileId = player.currentFileId ?? activeFile.value?.id
  if (!row || fileId == null) return ''
  for (const season of row.seasons ?? []) {
    for (const episode of season.episodes ?? []) {
      if (episode.fileId !== fileId) continue
      const parts = [
        t('episodeName1' /* i18n: 第 {name1} 集 */, {
          name1: episode.episodeNumber,
        }),
      ]
      if (episode.title) parts.push(episode.title)
      const dur = formatDuration(episode.duration)
      if (dur) parts.push(dur)
      return parts.join(' · ')
    }
  }
  const extra = (row.extras ?? []).find((item) => item.fileId === fileId)
  if (extra) {
    const dur = formatDuration(extra.duration)
    return dur
      ? `${extra.title || t('specials' /* i18n: 特典 */)} · ${dur}`
      : extra.title || t('specials' /* i18n: 特典 */)
  }
  return ''
})
function formatDuration(seconds?: number | null): string {
  if (!seconds || !Number.isFinite(seconds) || seconds <= 0) return ''
  return fmtDuration(seconds)
}
/** 当前文件的音轨；多于一条时播放器才显示切换入口 */
const audioTracks = ref<AudioTrack[]>([])
watch(
  () => [player.visible, player.currentId, activeFile.value?.id] as const,
  async ([visible, id, fileId]) => {
    audioTracks.value = []
    if (!visible || id == null || fileId == null) return
    try {
      const list = await getAudioTracks(id, fileId)
      if (player.visible && player.currentId === id && activeFile.value?.id === fileId) {
        audioTracks.value = list
      }
    } catch {
      audioTracks.value = []
    }
  },
  {
    immediate: true,
  },
)

/** 当前资源的字幕轨；按集过滤，资源级（episodeId 为空）始终可用 */
const tracks = ref<SubtitleTrack[]>([])
const preferredTrackId = computed(() => {
  const seek = player.seekRequest
  return seek?.fileId === activeFile.value?.id ? seek?.trackId : undefined
})
const subtitleRefresh = ref(0)
const subtitleEpisodeId = computed(() => {
  const fileId = player.currentFileId ?? activeFile.value?.id
  if (fileId == null) return null
  for (const season of current.value?.seasons ?? []) {
    for (const episode of season.episodes ?? []) {
      if (episode.fileId === fileId) return episode.id ?? null
    }
  }
  return null
})
watch(
  () =>
    [
      player.visible,
      player.currentId,
      subtitleEpisodeId.value,
      subtitleRefresh.value,
      player.seekRequest,
    ] as const,
  async ([visible, id, episodeId, refresh, seek]) => {
    tracks.value = []
    if (!visible || id == null) return
    try {
      const all = await getSubtitles(id)
      if (
        !player.visible ||
        player.currentId !== id ||
        subtitleEpisodeId.value !== episodeId ||
        subtitleRefresh.value !== refresh ||
        player.seekRequest !== seek
      )
        return
      tracks.value = all.filter((track) => track.episodeId == null || track.episodeId === episodeId)
    } catch {
      if (
        player.currentId === id &&
        subtitleEpisodeId.value === episodeId &&
        player.seekRequest === seek
      )
        tracks.value = []
    }
  },
  {
    immediate: true,
  },
)

async function onDeleteTrack(id: number): Promise<void> {
  const ok = await notify.confirm({
    title: t('deleteSubtitles' /* i18n: 删除字幕 */),
    content: t(
      'removeThisSubtitleTrackFromThe' /* i18n: 从当前资源移除这条字幕轨？文件本身不会被删除。 */,
    ),
  })
  if (!ok) return
  try {
    await detachSubtitle(id)
    subtitleRefresh.value += 1
    notify.toast.success(t('subtitleRemoved' /* i18n: 字幕已移除 */))
  } catch {
    notify.toast.error(t('failedToRemoveSubtitle' /* i18n: 移除字幕失败 */))
  }
}
watch(
  () => [player.visible, player.currentId, activeFile.value?.id, player.seekRequest] as const,
  async ([visible, id, fileId, seek]) => {
    startPosition.value = 0
    lastReported = 0
    lastSnapshot = null
    resumeReady.value = false
    if (!visible || id == null || fileId == null) return
    if (seek?.fileId === fileId) {
      startPosition.value = lastReported = seek.position
      resumeReady.value = true
      return
    }
    try {
      const saved = await getPlaybackProgress(id, fileId)
      if (
        !player.visible ||
        player.currentId !== id ||
        activeFile.value?.id !== fileId ||
        player.seekRequest !== seek
      )
        return
      if (saved && !saved.completed && saved.position > 0) {
        startPosition.value = saved.position
        lastReported = saved.position
      }
    } catch {
      // 读不到续播位置不影响正常播放
    } finally {
      if (
        player.visible &&
        player.currentId === id &&
        activeFile.value?.id === fileId &&
        player.seekRequest === seek
      ) {
        resumeReady.value = true
      }
    }
  },
  {
    immediate: true,
  },
)
function onProgress(payload: { position: number; duration: number; ended: boolean }): void {
  lastSnapshot = {
    position: payload.position,
    duration: payload.duration,
  }
  if (payload.ended) {
    void handleEnded()
    return
  }
  if (payload.duration <= 0) return
  if (Math.abs(payload.position - lastReported) < PROGRESS_REPORT_INTERVAL_SECONDS) return
  void flush(false)
}
async function handleEnded(): Promise<void> {
  await flush(true)
  if (autoNext.value && nextEpisode.value) playEpisode(nextEpisode.value)
}
async function flush(ended: boolean): Promise<void> {
  const resourceId = player.currentId
  const fileId = activeFile.value?.id
  const snapshot = lastSnapshot
  if (resourceId == null || fileId == null || snapshot == null) return
  if (snapshot.duration <= 0 && !ended) return
  lastReported = snapshot.position
  try {
    await putPlaybackProgress(resourceId, {
      fileId,
      position: ended ? snapshot.duration : snapshot.position,
      duration: snapshot.duration > 0 ? snapshot.duration : null,
    })
  } catch {
    // 进度上报失败不打扰用户
  }
}
async function close(): Promise<void> {
  await flush(false)
  player.close()
}
useOverlayEscape(overlayVisible, () => void close(), { exitFullscreenFirst: true })
onUnmounted(() => {
  void flush(false)
})
</script>

<style scoped lang="less">
.video-player-overlay {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  z-index: var(--sm-z-overlay);
  display: flex;
  background: #111;
}

.video-player-overlay__stage {
  position: relative;
  flex: 1;
  min-width: 0;
  min-height: 0;
}

.video-player-overlay__now {
  position: absolute;
  top: 12px;
  left: 12px;
  padding: 4px 10px;
  border-radius: 6px;
  background: rgb(0 0 0 / 55%);
  color: #fff;
  font-size: 13px;
  pointer-events: none;
}
.video-player-overlay__close {
  position: absolute;
  z-index: 21;
  top: 12px;
  right: 12px;
}

.video-player-overlay__nav {
  position: absolute;
  top: 12px;
  left: 50%;
  z-index: 21;
  display: flex;
  gap: 6px;
  align-items: center;
  padding: 4px 8px;
  border-radius: 8px;
  background: rgb(0 0 0 / 60%);
  color: var(--sm-color-on-media);
  transform: translateX(-50%);
}

.video-player-overlay__nav :deep(.n-button) {
  color: var(--sm-color-on-media);
}

.video-player-overlay__auto {
  padding: 2px 8px;
  border: 1px solid rgb(255 255 255 / 35%);
  border-radius: 6px;
  background: transparent;
  color: rgb(255 255 255 / 70%);
  font-size: var(--sm-font-sm);
  cursor: pointer;
}

.video-player-overlay__auto.is-on {
  border-color: var(--sm-color-primary);
  background: var(--sm-color-primary);
  color: var(--sm-color-on-media);
}
</style>
