/**
 * 时间线的日期备注：加载、编辑与本地增量更新。
 */
import { ref, watch, type Ref } from 'vue'
import { getDateNotes, getSavedViewNote, type TimelineNote } from '@/infrastructure/http'
import { notify } from '@/application/notify'
import { t } from '@/i18n'
import type { PhotoTimeline as PhotoTimelineData } from '@/domain'

export function useTimelineNotes(timeline: Ref<PhotoTimelineData | null>) {
  const dateNotes = ref<Record<string, TimelineNote>>({})
  const noteOpen = ref(false)
  const noteDate = ref<string | null>(null)
  const noteDraft = ref<TimelineNote | null>(null)

  function editDateNote(date: string): void {
    noteDate.value = date
    noteDraft.value = dateNotes.value[date] ?? null
    noteOpen.value = true
  }

  function onDateNoteSaved(note: TimelineNote): void {
    if (!note.date) return
    dateNotes.value = { ...dateNotes.value, [note.date]: note }
    noteDraft.value = note
  }

  function onDateNoteDeleted(): void {
    if (!noteDate.value) return
    const next = { ...dateNotes.value }
    delete next[noteDate.value]
    dateNotes.value = next
    noteDraft.value = null
  }

  async function loadDateNotes(): Promise<void> {
    const days = timeline.value?.days ?? []
    if (!days.length) {
      dateNotes.value = {}
      return
    }
    const dates = days.map((day) => day.date).sort()
    try {
      const notes = await getDateNotes(dates[0], dates[dates.length - 1])
      dateNotes.value = Object.fromEntries(
        notes.flatMap((note) => (note.date ? [[note.date, note]] : [])),
      )
    } catch (error) {
      notify.fromError(error, { context: t('getDateNotes' /* i18n: 获取日期备注 */) })
    }
  }

  return {
    dateNotes,
    noteOpen,
    noteDate,
    noteDraft,
    editDateNote,
    onDateNoteSaved,
    onDateNoteDeleted,
    loadDateNotes,
  }
}

export function useSavedViewNote(viewId: () => number | undefined) {
  const note = ref<TimelineNote | null>(null)
  watch(viewId, async (id, _, onCleanup) => {
    let current = true
    onCleanup(() => (current = false))
    note.value = null
    if (id == null) return
    try {
      const result = await getSavedViewNote(id)
      if (current) note.value = result
    } catch (error) {
      if (current)
        notify.fromError(error, { context: t('loadTimelineNote' /* i18n: 读取时间线备注 */) })
    }
  })
  return note
}
