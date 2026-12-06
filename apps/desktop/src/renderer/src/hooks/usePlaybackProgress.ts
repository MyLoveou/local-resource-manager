import { getPlaybackProgress, putPlaybackProgress } from '@/infrastructure/http'

/** 播放器组件用的进度读写入口，避免组件直接依赖 infrastructure。 */
export function usePlaybackProgress() {
  return { getPlaybackProgress, putPlaybackProgress }
}
