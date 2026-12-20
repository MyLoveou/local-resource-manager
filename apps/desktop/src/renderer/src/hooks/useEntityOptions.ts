/**
 * 浏览筛选器的实体选项：标签、角色、扮演者。
 *
 * 标签跟随资源类型与词表修订号重拉；角色/扮演者只在需要时拉一次。拉取失败一律置空。
 */
import { ref, watch } from 'vue'
import { useLibraryStore } from '@/application/stores/library'
import { getTags, listCharacters, listPersons } from '@/infrastructure/http'
import type { ResourceType } from '@/domain'

export interface EntityOption {
  label: string
  value: number
}

export function useEntityOptions(type: () => ResourceType | undefined) {
  const library = useLibraryStore()
  const tagOptions = ref<EntityOption[]>([])
  const characterOptions = ref<EntityOption[]>([])
  const personOptions = ref<EntityOption[]>([])

  async function loadTags(): Promise<void> {
    // 本类标签：给类型时只拉该类型实际打过的标签；全库页不传类型（全部标签）
    try {
      const tags = await getTags(type())
      tagOptions.value = tags.flatMap((tag) =>
        tag.id === undefined ? [] : [{ label: tag.name, value: tag.id }],
      )
    } catch {
      tagOptions.value = []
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

  async function loadPersons(): Promise<void> {
    try {
      const persons = await listPersons()
      personOptions.value = persons.map((person) => ({ label: person.name, value: person.id }))
    } catch {
      personOptions.value = []
    }
  }

  async function reload(): Promise<void> {
    await Promise.all([loadTags(), loadCharacters(), loadPersons()])
  }

  watch(type, () => void loadTags())
  watch(
    () => library.tagsRevision,
    () => void loadTags(),
  )

  return {
    tagOptions,
    characterOptions,
    personOptions,
    loadTags,
    loadCharacters,
    loadPersons,
    reload,
  }
}
