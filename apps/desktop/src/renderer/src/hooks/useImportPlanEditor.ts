import { ref } from 'vue'
import { t } from '@/i18n'
import {
  reviseImport,
  type ImportPreview,
  type FileAssignment,
} from '@/infrastructure/http/imports'

export function useImportPlanEditor(plan: ImportPreview, onRevised: (plan: ImportPreview) => void) {
  type Draft = {
    file: string
    kind: FileAssignment['kind'] | ''
    season: number | ''
    episode: number | ''
  }
  const assigned = new Map<string, Draft>()
  for (const season of plan.seasons) {
    for (const ep of season.episodes) {
      assigned.set(ep.file, {
        file: ep.file,
        kind: 'episode',
        season: ep.season,
        episode: ep.episode,
      })
    }
  }
  for (const extra of plan.extras) {
    assigned.set(extra.file, { file: extra.file, kind: 'extra', season: 1, episode: '' })
  }
  const rows = ref<Draft[]>(
    (plan.sourceFiles ?? []).map(
      (file) =>
        assigned.get(file) ?? {
          file,
          kind: assigned.size ? 'exclude' : '',
          season: 1,
          episode: '',
        },
    ),
  )
  const error = ref('')
  const busy = ref(false)
  async function apply() {
    if (busy.value || !plan.draftId) return
    const files: FileAssignment[] = []
    for (const row of rows.value) {
      if (!row.kind) return
      files.push({
        file: row.file,
        kind: row.kind,
        season: row.kind === 'episode' && row.season !== '' ? row.season : null,
        episode: row.kind === 'episode' && row.episode !== '' ? row.episode : null,
      })
    }
    error.value = ''
    busy.value = true
    try {
      onRevised(await reviseImport(plan.draftId, files))
    } catch (cause) {
      const response = (cause as { response?: { data?: { message?: string } } }).response
      error.value = response?.data?.message || t('previewFailed' /* i18n: 预览失败 */)
    } finally {
      busy.value = false
    }
  }
  return { rows, busy, error, apply }
}
