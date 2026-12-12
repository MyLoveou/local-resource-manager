/**
 * 剧集详情页：作品取数、封面地址、选集/季面板与播放跳转。
 *
 * 页面只保留模板渲染；HTTP、播放与信息栏选中都收在这里。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getResource, resolveLibraryMediaUrl } from '@/infrastructure/http'
import { openResource } from '@/application/consume/consumeResource'
import { useSelectionStore } from '@/application/stores/selection'
import { canScrapeResourceType, isSeriesResourceType } from '@/domain'
import type { Resource } from '@/domain'
import { layerDepth } from '@/application/stores/overlayLayers'
import { t } from '@/i18n'

export function useSeriesDetail() {
  const route = useRoute()
  const router = useRouter()
  const selection = useSelectionStore()
  const resource = ref<Resource | null>(null)
  const canScrapeSeason = computed(() => {
    const type = resource.value?.type
    return type !== undefined && isSeriesResourceType(type) && canScrapeResourceType(type)
  })
  const error = ref('')
  const scrapeOpen = ref(false)
  const scrapeSeason = ref(1)
  const scrapeSeasonTitle = computed(() => {
    const season = (resource.value?.seasons ?? []).find(
      (item) => item.seasonNumber === scrapeSeason.value,
    )
    return season?.title ?? null
  })
  const selectedFileId = ref<number | null>(null)

  /** 点集：选中该集并让信息栏显示对应季；再点同一集才播放 */
  function onSelectEpisode(seasonNumber: number, fileId: number): void {
    if (selectedFileId.value === fileId) {
      void playEpisode(fileId)
      return
    }
    selectedFileId.value = fileId
    if (resource.value?.id != null) selection.select(resource.value.id)
    selection.selectSeason(seasonNumber)
  }
  function openSeasonPanel(seasonNumber: number): void {
    if (resource.value?.id != null) selection.select(resource.value.id)
    selection.selectSeason(seasonNumber)
  }
  function openSeasonScrape(seasonNumber: number): void {
    if (!canScrapeSeason.value) return
    scrapeSeason.value = seasonNumber
    scrapeOpen.value = true
  }
  const coverSrc = computed(() => {
    const row = resource.value
    if (!row) return ''
    const raw = row.coverUrl || row.thumbnailPath
    return raw ? resolveLibraryMediaUrl(raw) : ''
  })
  const episodeFileIds = computed(() =>
    (resource.value?.seasons ?? []).flatMap((season) =>
      (season.episodes ?? []).map((episode) => episode.fileId),
    ),
  )
  const hasEpisodes = computed(() => episodeFileIds.value.length > 0)
  const counts = computed(() => {
    if (!resource.value) return ''
    const seasons = resource.value.seasons ?? []
    const episodes = episodeFileIds.value.length
    const extras = (resource.value.extras ?? []).length
    if (!seasons.length && !extras) return ''
    return t(
      'seasonName1Name2EpisodesName3Extras' /* i18n: {name1} 季 · {name2} 集 · {name3} 特典 */,
      {
        name1: seasons.length,
        name2: episodes,
        name3: extras,
      },
    )
  })
  async function load(): Promise<void> {
    const id = Number(route.params.id)
    error.value = ''
    if (!Number.isFinite(id) || id <= 0) {
      error.value = t('workNotFound' /* i18n: 作品不存在 */)
      return
    }
    try {
      resource.value = await getResource(id)
    } catch {
      resource.value = null
      error.value = t('workNotFoundOrFailedTo' /* i18n: 作品不存在或加载失败 */)
    }
  }
  async function playEpisode(fileId: number): Promise<void> {
    const row = resource.value
    if (!row) return
    await openResource(row, {
      playlist: episodeFileIds.value,
      fileId,
    })
  }
  function goBack(): void {
    if (window.history.length > 1) router.back()
    else void router.push('/library/anime')
  }
  function onKey(event: KeyboardEvent): void {
    if (event.key !== 'Escape') return
    // 有媒体覆盖层打开时，Esc 归覆盖层栈（一次只关一层），不顺手退出页面。
    if (layerDepth() > 0) return
    goBack()
  }
  watch(() => route.params.id, load, {
    immediate: true,
  })
  onMounted(() => window.addEventListener('keydown', onKey))
  onBeforeUnmount(() => window.removeEventListener('keydown', onKey))

  return {
    resource,
    error,
    canScrapeSeason,
    scrapeOpen,
    scrapeSeason,
    scrapeSeasonTitle,
    selectedFileId,
    coverSrc,
    hasEpisodes,
    counts,
    load,
    playEpisode,
    goBack,
    onSelectEpisode,
    openSeasonPanel,
    openSeasonScrape,
  }
}
