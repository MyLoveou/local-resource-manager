/** 同一集版本管理的数据与动作；组件只负责展示。 */
import { computed, ref, type Ref } from 'vue'
import { formatBytes } from '@/domain/format'
import { getResource } from '@/infrastructure/http/resources'
import {
  addEpisodeFile,
  listEpisodeFiles,
  removeEpisodeFile,
  setDefaultEpisodeFile,
  type EpisodeFileVersion,
} from '@/infrastructure/http/episodeFiles'

export function useEpisodeVersions(resourceId: Ref<number>, episodeId: Ref<number>) {
  const versions = ref<EpisodeFileVersion[]>([])
  const files = ref<{ id: number; name: string; size?: number | null }[]>([])
  const candidate = ref<number | null>(null)
  const busy = ref(false)

  const candidateOptions = computed(() =>
    files.value.map((file) => ({
      label: `${file.name} · ${sizeLabel(file.size)}`,
      value: file.id,
      disabled: versions.value.some((item) => item.fileId === file.id),
    })),
  )

  function sizeLabel(size?: number | null): string {
    return size ? formatBytes(size) : '—'
  }

  async function load(): Promise<void> {
    busy.value = true
    try {
      const [list, resource] = await Promise.all([
        listEpisodeFiles(resourceId.value, episodeId.value),
        getResource(resourceId.value),
      ])
      versions.value = list
      files.value = (resource.files ?? [])
        .filter((file) => file.role === 'primary' || file.role === 'episode')
        .map((file) => ({
          id: Number(file.id),
          name: file.path.split(/[\\/]/).pop() ?? String(file.id),
          size: file.size,
        }))
    } finally {
      busy.value = false
    }
  }

  async function run(action: () => Promise<EpisodeFileVersion[]>): Promise<boolean> {
    if (busy.value) return false
    busy.value = true
    try {
      versions.value = await action()
      return true
    } finally {
      busy.value = false
    }
  }

  async function add(): Promise<boolean> {
    const fileId = candidate.value
    if (!fileId) return false
    const ok = await run(() => addEpisodeFile(resourceId.value, episodeId.value, fileId))
    if (ok) candidate.value = null
    return ok
  }

  function remove(fileId: number): Promise<boolean> {
    return run(() => removeEpisodeFile(resourceId.value, episodeId.value, fileId))
  }

  function setDefault(fileId: number): Promise<boolean> {
    return run(() => setDefaultEpisodeFile(resourceId.value, episodeId.value, fileId))
  }

  return {
    versions,
    candidate,
    candidateOptions,
    busy,
    sizeLabel,
    load,
    add,
    remove,
    setDefault,
  }
}
