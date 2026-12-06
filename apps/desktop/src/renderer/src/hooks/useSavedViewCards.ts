/**
 * 已保存视图（时间线 / 地图规则）列表的卡片数据。
 *
 * 取数逻辑留在视图里（Timelines 与 Maps 的查询参数不同），
 * 这里统一卡片形状、loading 状态与错误提示，避免两个列表页各写一份。
 */
import { ref } from 'vue'
import { notify } from '@/application/notify'
import { t } from '@/i18n'
import type { PhotoTimeline, PhotoTile, SavedView } from '@/domain'

/** 列表页卡片 */
export interface SavedViewCard {
  id: number
  name: string
  count: number
  previews: string[]
}

/** 一次加载的结果 */
export interface SavedViewCardsData {
  allCount: number
  cards: SavedViewCard[]
}

const LOAD_ERROR_KEY = {
  timeline: 'loadTimelines' /* i18n: 读取时间线 */,
  map: 'loadMap' /* i18n: 读取地图 */,
} as const

/** 取前 3 张有缩略图的预览 */
export function previewOf(tiles: PhotoTile[]): string[] {
  return tiles.slice(0, 3).flatMap((tile) => (tile.thumbnailPath ? [tile.thumbnailPath] : []))
}

/** 把保存视图 + 统计结果转成一张卡片 */
export function toSavedViewCard(view: SavedView, timeline: PhotoTimeline): SavedViewCard {
  return {
    id: view.id,
    name: view.name,
    count: timeline.total,
    previews: previewOf([...timeline.days.flatMap((day) => day.photos), ...timeline.unknownPhotos]),
  }
}

/** 卡片列表状态；load 的取数回调由视图提供 */
export function useSavedViewCards(kind: 'timeline' | 'map') {
  const cards = ref<SavedViewCard[]>([])
  const allCount = ref(0)
  const loading = ref(false)
  let generation = 0

  async function load(source: () => Promise<SavedViewCardsData>): Promise<void> {
    const started = ++generation
    loading.value = true
    try {
      const data = await source()
      if (started !== generation) return
      allCount.value = data.allCount
      cards.value = data.cards
    } catch (error) {
      if (started !== generation) return
      notify.fromError(error, {
        context: t(LOAD_ERROR_KEY[kind]),
      })
    } finally {
      if (started === generation) loading.value = false
    }
  }

  return { cards, allCount, loading, load }
}
