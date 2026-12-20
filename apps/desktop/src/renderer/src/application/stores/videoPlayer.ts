/**
 * 视频播放器覆盖层状态。
 */
import { acceptHMRUpdate, defineStore } from 'pinia'
import { ref } from 'vue'
import { useSelectionStore } from './selection'

export const useVideoPlayerStore = defineStore('videoPlayer', () => {
  const visible = ref(false)
  const playlistIds = ref<number[]>([])
  const currentId = ref<number | null>(null)
  const currentFileId = ref<number | null>(null)
  const seekRequest = ref<{ fileId: number; position: number; trackId?: number } | null>(null)
  const seekSequence = ref(0)
  const selection = useSelectionStore()

  function open(
    id: number,
    ids: number[],
    fileId?: number | null,
    seek?: { position: number; trackId?: number },
  ): void {
    playlistIds.value = ids
    currentId.value = id
    currentFileId.value = fileId ?? null
    seekRequest.value = fileId != null && seek ? { fileId, ...seek } : null
    if (seekRequest.value) seekSequence.value++
    visible.value = true
    selection.select(id)
  }

  function close(): void {
    visible.value = false
    currentId.value = null
    currentFileId.value = null
    seekRequest.value = null
    playlistIds.value = []
  }

  return { visible, playlistIds, currentId, currentFileId, seekRequest, seekSequence, open, close }
})

if (import.meta.hot) {
  import.meta.hot.accept(acceptHMRUpdate(useVideoPlayerStore, import.meta.hot))
}
