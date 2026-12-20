/**
 * 已保存视图（时间线 / 地图规则）列表页：卡片取数、路由跳转与库变更刷新。
 *
 * 列表页只负责模板与编辑器开关；HTTP 调用与 library store 失效信号都收在这里，
 * 让 Timelines / Maps 两个页面保持零 infrastructure / store 依赖。
 */
import { computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useLibraryStore } from '@/application/stores/library'
import { getPhotoTimeline, listSavedViews } from '@/infrastructure/http'
import type { SavedViewFilters, TimelineScope } from '@/domain'
import { photoViewScopeFor, savedPhotoViewScope } from '@/domain/capabilities'
import {
  toSavedViewCard,
  useSavedViewCards,
  type SavedViewCard,
  type SavedViewCardsData,
} from './useSavedViewCards'

export type SavedViewListKind = 'timeline' | 'map'

/** 时间线与地图的查询参数不同：地图只看有坐标的图片，规则页默认含未定时项。 */
function photoQuery(
  kind: SavedViewListKind,
  scope: TimelineScope,
  filters?: Partial<SavedViewFilters>,
) {
  if (kind === 'map') {
    return {
      scope,
      includeAll: true,
      imageRule: filters?.image,
      videoRule: filters?.video,
      tagIds: filters?.tagIds?.length ? filters.tagIds : undefined,
      characterIds: filters?.characterIds?.length ? filters.characterIds : undefined,
      personIds: filters?.personIds?.length ? filters.personIds : undefined,
      dateFrom: filters?.dateFrom,
      dateTo: filters?.dateTo,
      includeUntimed: true,
      mapVisible: true,
      mapOnly: true,
    }
  }
  return {
    scope,
    imageRule: filters?.image,
    videoRule: filters?.video,
    tagIds: filters?.tagIds,
    dateFrom: filters?.dateFrom,
    dateTo: filters?.dateTo,
    includeUntimed: filters?.includeUntimed,
  }
}

export function useSavedViewList(kind: SavedViewListKind) {
  const route = useRoute()
  const router = useRouter()
  const library = useLibraryStore()
  const { cards, allCount, loading, load } = useSavedViewCards(kind)
  const type = computed(() => photoViewScopeFor(route.params.type, kind))
  const pathSegment = kind === 'timeline' ? 'timelines' : 'maps'
  const basePath = kind === 'timeline' ? '/timelines' : '/maps'

  async function loadCards(): Promise<SavedViewCardsData> {
    const routeType = route.params.type
    const [views, all] = await Promise.all([
      listSavedViews(undefined, kind),
      getPhotoTimeline(photoQuery(kind, type.value || 'media')),
    ])
    const next: SavedViewCard[] = []
    for (const view of views) {
      const scope = savedPhotoViewScope(routeType, kind, view.scope)
      if (!scope) continue
      next.push(
        toSavedViewCard(view, await getPhotoTimeline(photoQuery(kind, scope, view.filters))),
      )
    }
    return { allCount: all.total, cards: next }
  }

  function refresh(): void {
    void load(loadCards)
  }

  function open(id: string): void {
    void router.push(
      type.value ? `/library/${type.value}/${pathSegment}/${id}` : `${basePath}/${id}`,
    )
  }

  watch(type, refresh)
  watch(
    () => [
      library.savedViewsRevision,
      library.resourceRevision('image') + library.resourceRevision('video'),
      library.watchRevision,
    ],
    refresh,
  )
  onMounted(refresh)

  return { cards, allCount, loading, refresh, open }
}
