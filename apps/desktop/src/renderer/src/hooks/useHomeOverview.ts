/**
 * 首页概览：最近添加/继续观看/合集/时间线/概览卡片与消费记录。
 *
 * 页面只保留模板渲染；取数、播放打开、标签格式化与库版本刷新都收在这里。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  getHome,
  getResumeList,
  resolveCardImageUrl,
  resolveLibraryMediaUrl,
} from '@/infrastructure/http'
import type { ResumeItem } from '@/domain/progress'
import { openResource } from '@/application/consume/consumeResource'
import type { ConsumptionItem, HomeSummary, Resource, ResourceType, SavedView } from '@/domain'
import { profileFor } from '@/domain'
import { formatDuration } from '@/domain/format'
import { typeMap } from '@/utils/typeMap'
import { useLibraryStore } from '@/application/stores/library'
import { notify } from '@/application/notify'
import { useSectionVisibilityStore } from '@/application/stores/sectionVisibility'
import { t } from '@/i18n'

export function useHomeOverview() {
  const ACTION_LABEL: Record<string, string> = {
    embedded: t('playInline' /* i18n: 内嵌播放 */),
    system: t('openWithSystem' /* i18n: 系统打开 */),
    command: t('openWithCommand' /* i18n: 命令打开 */),
    workbench: t('workbench' /* i18n: 工作台 */),
    open: t('open' /* i18n: 打开 */),
  }
  const overviewData = ref<HomeSummary | null>(null)
  const resumeList = ref<ResumeItem[]>([])
  const router = useRouter()
  const sectionVisibility = useSectionVisibilityStore()
  // 工作目录管理暂不提供：历史 work_directory 记录不再出现在首页任务/最近列表。
  const activeWork = computed(() =>
    (overviewData.value?.activeWork ?? []).filter((item) => item.type !== 'work_directory'),
  )
  const recentConsumption = computed(() =>
    (overviewData.value?.recentConsumption ?? []).filter((item) => item.type !== 'work_directory'),
  )
  const recent = computed(() =>
    (overviewData.value?.recent ?? []).filter((item) => item.type !== 'work_directory'),
  )
  const collections = computed(() => overviewData.value?.collections ?? [])
  const savedTimelines = computed(() => overviewData.value?.savedTimelines ?? [])
  const visibleStats = computed(() =>
    Object.entries(overviewData.value?.stats.byType ?? {})
      .filter(([type]) => {
        // 工作目录不计入资源库类型卡片：点击无对应资源库页面，改由「进行中的工作」打开
        if (type === 'work_directory') return false
        const path = profileFor(type as ResourceType)?.routePath
        return !path || !sectionVisibility.isPathHidden(path)
      })
      .map(([type, count]) => ({
        type,
        count,
      })),
  )
  const hasOverviewData = computed(() => {
    const data = overviewData.value
    if (!data) return false
    return (
      recent.value.length > 0 ||
      collections.value.length > 0 ||
      savedTimelines.value.length > 0 ||
      visibleStats.value.some((item) => item.count > 0) ||
      activeWork.value.length > 0 ||
      recentConsumption.value.length > 0 ||
      resumeList.value.length > 0
    )
  })
  function typeLabel(type: string): string {
    return typeMap[type as ResourceType] ?? type
  }
  function previewsFor(type: string): string[] {
    return overviewData.value?.stats.previewsByType?.[type] ?? []
  }
  function actionLabel(action: string): string {
    return ACTION_LABEL[action] ?? action
  }
  function formatDateTime(value?: string | null): string {
    return value ? value.replace('T', ' ').slice(0, 16) : ''
  }
  function openType(type: string): void {
    // 工作目录不是资源库类型：卡片已过滤，这里兜底，避免跳转到不存在的 /work
    if (type === 'work_directory') return
    const profile = profileFor(type as ResourceType)
    void router.push(profile?.routePath ?? `/library/${type}`)
  }
  function openWork(item: Resource): void {
    if (item.id == null) return
    // 工作目录直接交给系统文件管理器打开，不再跳 /work
    if (item.type === 'work_directory') {
      void openResource(item)
      return
    }
    void router.push({
      path: `/library/${item.type}`,
      query: {
        select: String(item.id),
      },
    })
  }
  function openConsumed(item: ConsumptionItem): void {
    if (item.type === 'work_directory') {
      void openResource({
        id: item.resourceId,
        type: 'work_directory',
      })
      return
    }
    void router.push({
      path: `/library/${item.type}`,
      query: {
        select: String(item.resourceId),
      },
    })
  }
  function openRecent(item: Resource): void {
    if (item.id == null) return
    void openResource(item, {
      playlist: [item.id],
    })
  }
  function resumeLabel(item: ResumeItem): string {
    const parts: string[] = []
    if (item.seasonNumber)
      parts.push(
        t('seasonName1' /* i18n: 第 {name1} 季 */, {
          name1: item.seasonNumber,
        }),
      )
    if (item.episodeNumber)
      parts.push(
        t('episodeName1' /* i18n: 第 {name1} 集 */, {
          name1: item.episodeNumber,
        }),
      )
    const remain = item.duration ? Math.max(0, Math.round(item.duration - item.position)) : 0
    parts.push(
      remain > 0
        ? t('name1Left' /* i18n: 剩余 {name1} */, {
            name1: formatDuration(remain),
          })
        : `${Math.round(item.percent)}%`,
    )
    return parts.join(' · ')
  }
  function resumePlayback(item: ResumeItem): void {
    void openResource(
      {
        id: item.resourceId,
        type: item.type as ResourceType,
      },
      {
        playlist: [item.resourceId],
        fileId: item.fileId,
      },
    )
  }
  function openLibrary(): void {
    void router.push('/library/image')
  }
  function openTimeline(item: SavedView): void {
    void router.push(`/timelines/${item.id}`)
  }
  const initOverviewData = async (): Promise<void> => {
    try {
      overviewData.value = await getHome()
    } catch (err) {
      notify.fromError(err, {
        context: t('failedToLoadHomeData' /* i18n: 读取首页数据失败 */),
      })
    }
    try {
      resumeList.value = (await getResumeList(8)).items
    } catch {
      resumeList.value = []
    }
  }
  onMounted(() => {
    void initOverviewData()
  })
  const library = useLibraryStore()
  watch(
    () => library.homeRevision,
    () => {
      void initOverviewData()
    },
  )

  return {
    router,
    recent,
    resumeList,
    collections,
    savedTimelines,
    activeWork,
    recentConsumption,
    visibleStats,
    hasOverviewData,
    resolveCardImageUrl,
    resolveLibraryMediaUrl,
    formatDuration,
    typeLabel,
    previewsFor,
    actionLabel,
    formatDateTime,
    openType,
    openWork,
    openConsumed,
    openRecent,
    resumeLabel,
    resumePlayback,
    openLibrary,
    openTimeline,
  }
}
