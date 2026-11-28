/**
 * 时间线筛选器的选项：标签、角色、扮演者。
 *
 * 标签要跟随资源类型与词表修订号重新拉取；角色/扮演者只在挂载或弹层打开时取。
 */
import { ref, watch } from 'vue'
import { useLibraryStore } from '@/application/stores/library'
import { getTags, listCharacters, listPersons } from '@/infrastructure/http'
import type { ResourceType } from '@/domain'

export function useTimelineOptions(type: () => ResourceType) {
  const library = useLibraryStore()
  const tagOptions = ref<{ label: string; value: number }[]>([])
  const characterOptions = ref<{ label: string; value: number }[]>([])
  const personOptions = ref<{ label: string; value: number }[]>([])

  async function loadTagOptions(): Promise<void> {
    const tags = await getTags(type()).catch(() => [])
    tagOptions.value = tags.flatMap((tag) =>
      tag.id === undefined ? [] : [{ label: tag.name, value: tag.id }],
    )
  }

  async function loadPersons(): Promise<void> {
    try {
      const persons = await listPersons()
      personOptions.value = persons.map((person) => ({ label: person.name, value: person.id }))
    } catch {
      personOptions.value = []
    }
  }

  async function loadCharacters(): Promise<void> {
    try {
      const characters = await listCharacters()
      characterOptions.value = characters.map((character) => ({
        label: character.workName ? `${character.name} · ${character.workName}` : character.name,
        value: character.id,
      }))
    } catch {
      characterOptions.value = []
    }
  }

  watch(type, () => void loadTagOptions())
  watch(
    () => library.tagsRevision,
    () => void loadTagOptions(),
  )

  return {
    tagOptions,
    characterOptions,
    personOptions,
    loadTagOptions,
    loadPersons,
    loadCharacters,
  }
}
