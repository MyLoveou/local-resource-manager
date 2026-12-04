/**
 * 时间线 / 地图规则详情页的共用状态。
 *
 * `load` 只接受已经解析好的 id（null 表示「全部」聚合页），
 * 路由参数解析与页面专属逻辑（时间线备注、布局切换、includeUntimed 默认值）留在视图里。
 */
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { notify } from '@/application/notify'
import { useLibraryStore } from '@/application/stores/library'
import { deleteSavedView, getSavedView } from '@/infrastructure/http'
import { t } from '@/i18n'
import type { SavedView, SavedViewFilters, TimelineScope } from '@/domain'
import { photoViewScopeFor, savedPhotoViewScope } from '@/domain/capabilities'

type SavedViewKind = 'timeline' | 'map'

/** 按 kind 分支的 i18n key 与路由表 */
const KIND_TEXT = {
  timeline: {
    fallbackTitle: 'allMedia' /* i18n: 全部媒体 */,
    subtitleAll: 'imagesVideosGroupedByTime' /* i18n: 按时间聚合的图片 + 视频 */,
    datesAll: 'allTime' /* i18n: 全部时间 */,
    loadError: 'loadTimelines' /* i18n: 读取时间线 */,
    deleted: 'timelineDeleted' /* i18n: 时间线已删除 */,
    deleteError: 'deleteTimeline' /* i18n: 删除时间线 */,
    backPath: '/timelines',
    /** 时间线编辑器保存时已自行 invalidate，这里不再重复触发刷新 */
    invalidateOnSaved: false,
  },
  map: {
    fallbackTitle: 'allMaps' /* i18n: 全部地图 */,
    subtitleAll: 'gpsImagesCurrentlyAddedToThe' /* i18n: 当前加入地图的 GPS 图片 */,
    datesAll: 'anyDate' /* i18n: 不限日期 */,
    loadError: 'loadMapRules' /* i18n: 读取地图规则 */,
    deleted: 'mapRuleDeleted' /* i18n: 地图规则已删除 */,
    deleteError: 'deleteMapRule' /* i18n: 删除地图规则 */,
    backPath: '/maps',
    invalidateOnSaved: true,
  },
} as const

const SCOPE_LABEL = {
  media: 'imagesVideos' /* i18n: 图片 + 视频 */,
  image: 'images' /* i18n: 图片 */,
  video: 'videos' /* i18n: 视频 */,
} as const

/** 空筛选规则；includeUntimed 的默认值随视图不同 */
export function emptyFilters(includeUntimed: boolean): SavedViewFilters {
  return {
    image: {
      include: [],
      exclude: [],
    },
    video: {
      include: [],
      exclude: [],
    },
    tagIds: [],
    characterIds: [],
    personIds: [],
    includeUntimed,
  }
}

export function useSavedViewDetail(kind: SavedViewKind) {
  const router = useRouter()
  const route = useRoute()
  const library = useLibraryStore()
  const text = KIND_TEXT[kind]
  const view = ref<SavedView | null>(null)
  const loading = ref(false)
  let loadGeneration = 0

  const typeScope = computed(() => photoViewScopeFor(route.params.type, kind))
  const backPath = computed(() =>
    typeScope.value ? `/library/${route.params.type}${text.backPath}` : text.backPath,
  )
  const scope = computed<TimelineScope>(
    () => savedPhotoViewScope(route.params.type, kind, view.value?.scope) ?? 'media',
  )
  const title = computed(() => view.value?.name ?? t(text.fallbackTitle))
  const scopeLabel = computed(() => t(SCOPE_LABEL[scope.value]))

  const subtitle = computed(() => {
    const filter = view.value?.filters
    if (!filter) return typeScope.value ? scopeLabel.value : t(text.subtitleAll)
    const dates =
      filter.dateFrom || filter.dateTo
        ? `${filter.dateFrom ?? '…'} ~ ${filter.dateTo ?? '…'}`
        : t(text.datesAll)
    // 时间线把范围前置到日期前，地图用整句模板
    return kind === 'timeline'
      ? `${scopeLabel.value} · ${dates}`
      : t('name1ClickAClusterToView' /* i18n: {name1} · 点击聚合点查看照片 */, { name1: dates })
  })

  async function load(id: number | null): Promise<void> {
    const generation = ++loadGeneration
    view.value = null
    loading.value = id !== null
    if (id === null) return
    try {
      const saved = await getSavedView(id)
      if (generation !== loadGeneration) return
      if (saved.kind !== kind || !savedPhotoViewScope(route.params.type, kind, saved.scope)) {
        void router.replace(backPath.value)
        return
      }
      view.value = saved
    } catch (error) {
      if (generation !== loadGeneration) return
      notify.fromError(error, {
        context: t(text.loadError),
      })
      void router.replace(backPath.value)
    } finally {
      if (generation === loadGeneration) loading.value = false
    }
  }

  function onSaved(next: SavedView): void {
    if (text.invalidateOnSaved) {
      library.invalidate({
        savedViews: true,
        home: true,
      })
    }
    if (view.value?.id !== next.id) return
    if (!savedPhotoViewScope(route.params.type, kind, next.scope)) {
      void router.replace(backPath.value)
      return
    }
    view.value = next
  }

  async function remove(): Promise<void> {
    const current = view.value
    if (!current) return
    try {
      await deleteSavedView(current.id)
      library.invalidate({
        savedViews: true,
        home: true,
      })
      notify.toast.success(t(text.deleted))
      if (view.value?.id === current.id) void router.push(backPath.value)
    } catch (error) {
      notify.fromError(error, {
        context: t(text.deleteError),
      })
    }
  }

  return { view, loading, load, onSaved, remove, subtitle, title, scopeLabel, scope, backPath }
}
