/**
 * 信息栏的角色 / 扮演者关联：选项加载与批量替换。
 */
import { computed, ref, type Ref } from 'vue'
import { notify } from '@/application/notify'
import { useLibraryStore } from '@/application/stores/library'
import { listCharacters, listPersons, patchResource } from '@/infrastructure/http'
import { t } from '@/i18n'
import type { Resource } from '@/domain'

export function useInfoPanelRelations(deps: {
  selectedId: Ref<number | null>
  resource: Ref<Resource | null>
}) {
  const library = useLibraryStore()
  const characterBusy = ref(false)
  const characterOptions = ref<{ label: string; value: number }[]>([])
  const personBusy = ref(false)
  const personOptions = ref<{ label: string; value: number }[]>([])

  const characterIds = computed(() =>
    (deps.resource.value?.characters ?? []).map((character) => character.id),
  )
  const personIds = computed(() => (deps.resource.value?.persons ?? []).map((person) => person.id))

  async function loadCharacterOptions(): Promise<void> {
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

  async function loadPersonOptions(): Promise<void> {
    try {
      const persons = await listPersons()
      personOptions.value = persons.map((person) => ({ label: person.name, value: person.id }))
    } catch {
      personOptions.value = []
    }
  }

  async function updatePersons(ids: number[]): Promise<void> {
    const id = deps.selectedId.value
    if (id === null) return
    personBusy.value = true
    try {
      const patched = await patchResource(id, { personIds: ids })
      deps.resource.value = patched
      library.invalidate({ resources: [patched.type], home: true })
    } catch (error) {
      notify.fromError(error, { context: t('74c121b031fa45db') })
    } finally {
      personBusy.value = false
    }
  }

  async function updateCharacters(ids: number[]): Promise<void> {
    const id = deps.selectedId.value
    if (id === null) return
    characterBusy.value = true
    try {
      const patched = await patchResource(id, { characterIds: ids })
      deps.resource.value = patched
      library.invalidate({ resources: [patched.type], home: true })
    } catch (error) {
      notify.fromError(error, { context: t('031f2cd69e56cae5') })
    } finally {
      characterBusy.value = false
    }
  }

  return {
    characterBusy,
    characterOptions,
    personBusy,
    personOptions,
    characterIds,
    personIds,
    loadCharacterOptions,
    loadPersonOptions,
    updatePersons,
    updateCharacters,
  }
}
