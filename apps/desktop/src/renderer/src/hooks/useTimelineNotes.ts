/**
 * 时间线的日期备注：加载、编辑与本地增量更新。
 */
import { ref, type Ref } from 'vue'
import { getDateNotes, type TimelineNote } from '@/infrastructure/http'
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
      notify.fromError(error, { context: t('a74f009bc928f630') })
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
