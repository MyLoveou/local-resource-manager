/**
 * 时间线的排版与虚拟滚动。
 *
 * 从 PhotoTimeline 抽出：日段高度、Justified 布局、月份分组、虚拟项和滚动定位。
 */
import { computed, nextTick, watch, type Ref } from 'vue'
import { useVirtualizer } from '@tanstack/vue-virtual'
import justifiedLayout from 'justified-layout'
import { t } from '@/i18n'
import type { PhotoTimeline as PhotoTimelineData, PhotoTimelineDay, PhotoTile } from '@/domain'
import type { TimelineNote } from '@/infrastructure/http'

type LayoutResult = ReturnType<typeof justifiedLayout>

export interface MonthGroup {
  key: string
  label: string
  days: PhotoTimelineDay[]
}

export interface VirtualDay {
  key: string
  date: string
  day: PhotoTimelineDay
  monthLabel: string | null
  unknown: boolean
}

export function useTimelineVirtual(deps: {
  timeline: Ref<PhotoTimelineData | null>
  dateNotes: Ref<Record<string, TimelineNote>>
  scrollRef: Ref<HTMLElement | null>
  layoutWidth: Ref<number>
}) {
  function layoutFor(photos: PhotoTile[]): LayoutResult {
    if (photos.length === 0) {
      return { containerHeight: 0, widowCount: 0, boxes: [] }
    }
    const ratios = photos.map((photo) =>
      photo.width && photo.height ? photo.width / photo.height : 4 / 3,
    )
    return justifiedLayout(ratios, {
      containerWidth: deps.layoutWidth.value,
      targetRowHeight: 220,
      boxSpacing: 6,
      containerPadding: 0,
    })
  }

  const dayLayouts = computed(() => {
    const map = new Map<string, LayoutResult>()
    for (const day of deps.timeline.value?.days ?? []) {
      map.set(day.date, layoutFor(day.photos))
    }
    return map
  })

  function layoutForDay(date: string): LayoutResult {
    return dayLayouts.value.get(date) ?? { containerHeight: 0, widowCount: 0, boxes: [] }
  }

  const unknownLayout = computed(() => layoutFor(deps.timeline.value?.unknownPhotos ?? []))

  const months = computed<MonthGroup[]>(() => {
    const groups: MonthGroup[] = []
    for (const day of deps.timeline.value?.days ?? []) {
      const key = day.date.slice(0, 7)
      let group = groups.find((item) => item.key === key)
      if (!group) {
        const [yearText, monthText] = key.split('-')
        group = {
          key,
          label: t('monthName2Name1' /* i18n: {name1} 年 {name2} 月 */, {
            name1: yearText,
            name2: Number(monthText),
          }),
          days: [],
        }
        groups.push(group)
      }
      group.days.push(day)
    }
    return groups
  })

  const virtualDays = computed<VirtualDay[]>(() => {
    const items: VirtualDay[] = []
    for (const group of months.value) {
      group.days.forEach((day, index) => {
        items.push({
          key: day.date,
          date: day.date,
          day,
          monthLabel: index === 0 ? group.label : null,
          unknown: false,
        })
      })
    }
    const unknown = deps.timeline.value?.unknownPhotos ?? []
    if (unknown.length > 0) {
      items.push({
        key: '__unknown__',
        date: '',
        day: { date: '', count: unknown.length, photos: unknown },
        monthLabel: t('unknownDate' /* i18n: 未知时间 */),
        unknown: true,
      })
    }
    return items
  })

  function estimateDayHeight(item: VirtualDay): number {
    const layout = item.unknown ? unknownLayout.value : layoutForDay(item.date)
    const note = item.date ? deps.dateNotes.value[item.date] : null
    const month = item.monthLabel ? 36 : 0
    const noteHeight = note ? (note.body ? 74 : 42) : 0
    return Math.max(90, month + layout.containerHeight + 44 + noteHeight)
  }

  const virtualizer = useVirtualizer(
    computed(() => ({
      count: virtualDays.value.length,
      getScrollElement: () => deps.scrollRef.value,
      estimateSize: (index: number) => estimateDayHeight(virtualDays.value[index]),
      overscan: 4,
    })),
  )

  const virtualItems = computed(() => virtualizer.value.getVirtualItems())
  const totalSize = computed(() => virtualizer.value.getTotalSize())

  watch(
    [deps.layoutWidth, deps.dateNotes],
    () => {
      void nextTick(() => virtualizer.value.measure())
    },
    { deep: true, flush: 'post' },
  )

  function measureDay(element: unknown): void {
    if (element instanceof Element) virtualizer.value.measureElement(element)
  }

  function scrollToMonth(key: string): void {
    const index = virtualDays.value.findIndex((item) => item.date.startsWith(key))
    if (index >= 0) virtualizer.value.scrollToIndex(index, { align: 'start' })
  }

  function dayLabel(date: string): string {
    const [yearText, monthText, dayText] = date.split('-').map(Number)
    if (!yearText || !monthText || !dayText) return date
    const weekday = [
      t('sun' /* i18n: 周日 */),
      t('mon' /* i18n: 周一 */),
      t('tue' /* i18n: 周二 */),
      t('wed' /* i18n: 周三 */),
      t('thu' /* i18n: 周四 */),
      t('fri' /* i18n: 周五 */),
      t('sat' /* i18n: 周六 */),
    ][new Date(yearText, monthText - 1, dayText).getDay()]
    return t('name1Name2Name3' /* i18n: {name1} 月 {name2} 日 · {name3} */, {
      name1: monthText,
      name2: dayText,
      name3: weekday,
    })
  }

  return {
    dayLayouts,
    layoutForDay,
    unknownLayout,
    months,
    virtualDays,
    estimateDayHeight,
    virtualizer,
    virtualItems,
    totalSize,
    measureDay,
    scrollToMonth,
    dayLabel,
  }
}
