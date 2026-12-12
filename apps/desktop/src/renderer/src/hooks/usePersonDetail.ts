/**
 * 扮演者详情页：详情、相关角色、合并候选与删除/合并动作。
 *
 * 与 useCharacterDetail 对称，页面只保留时间线布局与编辑器弹窗。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { notify } from '@/application/notify'
import {
  deletePerson,
  getPerson,
  getPersonCharacters,
  listPersons,
  mergePerson,
  resolveLibraryMediaUrl,
} from '@/infrastructure/http'
import type { CharacterBrief, Person } from '@/domain'
import { t } from '@/i18n'

export function usePersonDetail() {
  const route = useRoute()
  const router = useRouter()
  const person = ref<Person | null>(null)
  const loading = ref(true)
  const loadError = ref<string | null>(null)
  const characters = ref<CharacterBrief[]>([])
  const allPersons = ref<Person[]>([])
  const layout = ref<'stream' | 'grid'>('grid')
  const editOpen = ref(false)
  const mergeOpen = ref(false)
  const mergeSourceId = ref<number | null>(null)
  const mergeOptions = computed(() =>
    allPersons.value
      .filter((item) => item.id !== person.value?.id)
      .map((item) => ({
        label: item.name,
        value: item.id,
      })),
  )

  async function load(): Promise<void> {
    const id = Number(route.params.id)
    if (!Number.isFinite(id)) {
      void router.replace('/persons')
      return
    }
    loading.value = true
    loadError.value = null
    try {
      const [detail, roles, options] = await Promise.all([
        getPerson(id),
        getPersonCharacters(id),
        listPersons(),
      ])
      person.value = detail
      characters.value = roles
      allPersons.value = options
    } catch (error) {
      // 失败留在本页显示可重试错误态，跳走会让用户丢失重试入口。
      loadError.value = t('failedToLoad' /* i18n: 加载失败 */)
      notify.fromError(error, {
        context: t('loadCosplayers' /* i18n: 读取扮演者 */),
      })
    } finally {
      loading.value = false
    }
  }

  function onSaved(next: Person): void {
    person.value = next
    void load()
  }

  async function remove(): Promise<void> {
    if (!person.value) return
    try {
      await deletePerson(person.value.id)
      notify.toast.success(t('cosplayerDeleted' /* i18n: 扮演者已删除 */))
      void router.push('/persons')
    } catch (error) {
      notify.fromError(error, {
        context: t('deleteCosplayer' /* i18n: 删除扮演者 */),
      })
    }
  }

  async function merge(): Promise<void> {
    if (!person.value || mergeSourceId.value === null) return
    try {
      person.value = await mergePerson(person.value.id, mergeSourceId.value)
      mergeOpen.value = false
      mergeSourceId.value = null
      await load()
      notify.toast.success(t('cosplayerMerged' /* i18n: 扮演者已合并 */))
    } catch (error) {
      notify.fromError(error, {
        context: t('mergeCosplayer' /* i18n: 合并扮演者 */),
      })
    }
  }

  watch(
    () => route.params.id,
    () => void load(),
  )
  onMounted(() => void load())

  return {
    person,
    loading,
    loadError,
    characters,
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
