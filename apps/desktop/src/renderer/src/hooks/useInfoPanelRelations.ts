/**
 * 信息栏的角色 / 扮演者关联：选项加载与批量替换。
 */
import { computed, ref, type Ref } from 'vue'
import { notify } from '@/application/notify'
import { useLibraryStore } from '@/application/stores/library'
import {
  listCharacters,
  listPersons,
  patchResource,
  getResource,
  setPersonRole,
} from '@/infrastructure/http'
import { t } from '@/i18n'
import type { Resource } from '@/domain'
import type { CaptureInfoPanelSelection } from './useInfoPanelSelection'

export function useInfoPanelRelations(deps: {
  captureSelection: CaptureInfoPanelSelection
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
  const personRoles = computed(() => deps.resource.value?.persons ?? [])
  const roleBusy = ref(false)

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
    const target = deps.captureSelection()
    if (!target) return
    personBusy.value = true
    try {
      const patched = await patchResource(target.id, { personIds: ids })
      if (target.isCurrent()) deps.resource.value = patched
      library.invalidate({ resources: [patched.type], home: true })
    } catch (error) {
      notify.fromError(error, { context: t('failedToUpdatePerson' /* i18n: 更新人物失败 */) })
    } finally {
      personBusy.value = false
    }
  }

  async function updateCharacters(ids: number[]): Promise<void> {
    const target = deps.captureSelection()
    if (!target) return
    characterBusy.value = true
    try {
      const patched = await patchResource(target.id, { characterIds: ids })
      if (target.isCurrent()) deps.resource.value = patched
      library.invalidate({ resources: [patched.type], home: true })
    } catch (error) {
      notify.fromError(error, { context: t('failedToUpdateCharacter' /* i18n: 更新角色失败 */) })
    } finally {
      characterBusy.value = false
    }
  }

  async function setCredit(
    personId: number,
    patch: { role?: string | null; character?: string | null },
  ): Promise<void> {
    const target = deps.captureSelection()
    if (!target) return
    roleBusy.value = true
    try {
      await setPersonRole(target.id, personId, patch)
      const fresh = await getResource(target.id)
      if (target.isCurrent()) deps.resource.value = fresh
      library.invalidate({ resources: [fresh.type], home: true })
    } catch (error) {
      notify.fromError(error, { context: t('failedToUpdatePerson' /* i18n: 更新人物失败 */) })
    } finally {
      roleBusy.value = false
    }
  }

  async function setRole(personId: number, role: string | null): Promise<void> {
    await setCredit(personId, { role })
  }

  async function setCharacter(personId: number, character: string | null): Promise<void> {
    await setCredit(personId, { character })
  }

  return {
    characterBusy,
    characterOptions,
    personBusy,
    personOptions,
    personRoles,
    roleBusy,
    characterIds,
    personIds,
    loadCharacterOptions,
    loadPersonOptions,
    setRole,
    setCharacter,
    updatePersons,
    updateCharacters,
  }
}
