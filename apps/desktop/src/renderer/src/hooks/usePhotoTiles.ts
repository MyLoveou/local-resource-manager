/** 时间线数据摊平成瓦片列表，并派生出图片查看器 / 视频播放器的播放列表。 */
import { computed, type Ref } from 'vue'
import { openResource } from '@/infrastructure/consume/consumeResource'
import type { PhotoTile } from '@/domain'
import type { PhotoTimeline as PhotoTimelineData } from '@/domain'

export function usePhotoTiles(timeline: Ref<PhotoTimelineData | null>) {
  function allTiles(): PhotoTile[] {
    const pending = timeline.value
    if (!pending) return []
    return [...pending.days.flatMap((day) => day.photos), ...pending.unknownPhotos]
  }

  const gridTiles = computed(() => allTiles())
  const imageViewerIds = computed(() =>
    allTiles()
      .filter((photo) => photo.kind !== 'video')
      .map((photo) => photo.id),
  )
  const videoPlayerIds = computed(() =>
    allTiles()
      .filter((photo) => photo.kind === 'video')
      .map((photo) => photo.id),
  )

  function openPhoto(id: number): void {
    const tile = allTiles().find((photo) => photo.id === id)
    if (!tile) return
    void openResource(
      { id: tile.id, type: tile.kind },
      { playlist: tile.kind === 'video' ? videoPlayerIds.value : imageViewerIds.value },
    )
  }

  return { allTiles, gridTiles, imageViewerIds, videoPlayerIds, openPhoto }
}
