/**
 * 角色详情页：详情、所在合集、合并候选与删除/合并动作。
 *
 * 页面只保留布局开关与编辑器弹窗；HTTP 调用、通知与路由回退都收在这里。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { notify } from '@/application/notify'
import {
  deleteCharacter,
  getCharacter,
  getCharacterCollections,
  listCharacters,
  mergeCharacter,
  resolveLibraryMediaUrl,
} from '@/infrastructure/http'
import type { Character, Collection } from '@/domain'
import { t } from '@/i18n'

export function useCharacterDetail() {
  const route = useRoute()
  const router = useRouter()
  const character = ref<Character | null>(null)
  const collections = ref<Collection[]>([])
  const allCharacters = ref<Character[]>([])
  const layout = ref<'stream' | 'grid'>('grid')
  const editOpen = ref(false)
  const mergeOpen = ref(false)
  const mergeSourceId = ref<number | null>(null)
  const mergeOptions = computed(() =>
    allCharacters.value
      .filter((item) => item.id !== character.value?.id)
      .map((item) => ({
        label: item.workName ? `${item.name} · ${item.workName}` : item.name,
        value: item.id,
      })),
  )

  async function load(): Promise<void> {
    const id = Number(route.params.id)
    if (!Number.isFinite(id)) {
      void router.replace('/characters')
      return
    }
    try {
      const [detail, cards, options] = await Promise.all([
        getCharacter(id),
        getCharacterCollections(id),
        listCharacters(),
      ])
      character.value = detail
      collections.value = cards
      allCharacters.value = options
    } catch (error) {
      notify.fromError(error, {
        context: t('loadCharacter' /* i18n: 读取角色 */),
      })
      void router.replace('/characters')
    }
  }

  function onSaved(next: Character): void {
    character.value = next
    void load()
  }

  async function remove(): Promise<void> {
    if (!character.value) return
    try {
      await deleteCharacter(character.value.id)
      notify.toast.success(t('characterDeleted' /* i18n: 角色已删除 */))
      void router.push('/characters')
    } catch (error) {
      notify.fromError(error, {
        context: t('deleteCharacter' /* i18n: 删除角色 */),
      })
    }
  }

  async function merge(): Promise<void> {
    if (!character.value || mergeSourceId.value === null) return
    try {
      const merged = await mergeCharacter(character.value.id, mergeSourceId.value)
      character.value = merged
      mergeOpen.value = false
      mergeSourceId.value = null
      await load()
      notify.toast.success(t('charactersMerged' /* i18n: 角色已合并 */))
    } catch (error) {
      notify.fromError(error, {
        context: t('mergeCharacters' /* i18n: 合并角色 */),
      })
    }
  }

  watch(
    () => route.params.id,
    () => void load(),
  )
  onMounted(() => {
    void load()
  })

  return {
    character,
    collections,
    layout,
    editOpen,
    mergeOpen,
    mergeSourceId,
    mergeOptions,
    resolveLibraryMediaUrl,
    load,
    onSaved,
    remove,
    merge,
  }
}
