/**
 * 时间线筛选状态：URL 初始化、与父组件 props 同步。
 *
 * 从 PhotoTimeline 抽出，页面只保留加载、虚拟列表与交互。
 */
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'

export function useTimelineFilters(props: {
  tagIds: number[]
  characterIds: number[]
  personIds: number[]
}) {
  const route = useRoute()
  const includeAll = ref(false)
  const includeUntimed = ref(false)
  const year = ref<number | null>(null)
  const month = ref<number | null>(null)
  const tagIds = ref<number[]>([...props.tagIds])
  const characterIds = ref<number[]>([...props.characterIds])
  const personIds = ref<number[]>([...props.personIds])

  function readQuery(): void {
    const query = route.query
    includeAll.value = query.includeAll === '1'
    includeUntimed.value = query.includeUntimed === '1'
    year.value = query.year ? Number(query.year) : null
    month.value = query.month ? Number(query.month) : null
    tagIds.value = query.tagIds
      ? String(query.tagIds)
          .split(',')
          .flatMap((value) => {
            const id = Number(value)
            return Number.isFinite(id) ? [id] : []
          })
      : []
  }

  watch(
    () => props.tagIds,
    (value) => {
      tagIds.value = [...value]
    },
  )
  watch(
    () => props.characterIds,
    (value) => {
      characterIds.value = [...value]
    },
  )
  watch(
    () => props.personIds,
    (value) => {
      personIds.value = [...value]
    },
  )

  return { includeAll, includeUntimed, year, month, tagIds, characterIds, personIds, readQuery }
}
