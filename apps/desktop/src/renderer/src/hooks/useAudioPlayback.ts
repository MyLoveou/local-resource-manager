/** 网页层（hooks）适配：复用现有 audioPlayer 队列，不新建播放器。 */
import { computed } from 'vue'
import { useAudioPlayerStore } from '@/application/stores/audioPlayer'

export function useAudioPlayback() {
  const player = useAudioPlayerStore()
  const activeResourceId = computed(() => (player.visible ? player.currentId : null))

  function play(resourceId: number, playlistIds: number[]): void {
    player.open(resourceId, playlistIds)
  }

  return { activeResourceId, play }
}
