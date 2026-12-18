/** 合集级连续阅读：复用现有合集成员接口，合集上下文放 URL query（不新增后端接口）。 */
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { collectionMembers } from '@/infrastructure/http/collections'
import {
  collectionComics,
  comicIndex,
  nextComic,
  type CollectionComicEntry,
} from '@/domain/comicCollection'

export function useComicCollectionReader(
  collectionId: () => number | null,
  currentId: () => number,
) {
  const router = useRouter()
  const entries = ref<CollectionComicEntry[]>([])
  const loading = ref(false)
  let generation = 0

  const position = computed(() => comicIndex(entries.value, currentId()))
  const active = computed(() => position.value >= 0)
  const count = computed(() => entries.value.length)
  const next = computed(() => (active.value ? nextComic(entries.value, currentId()) : null))
  const atLast = computed(() => active.value && next.value === null)

  async function load(): Promise<void> {
    const id = collectionId()
    const current = ++generation
    entries.value = []
    if (id === null || !Number.isFinite(id)) return
    loading.value = true
    try {
      const members = await collectionMembers(id)
      if (current !== generation) return
      entries.value = collectionComics(members)
    } catch {
      if (current === generation) entries.value = []
    } finally {
      if (current === generation) loading.value = false
    }
  }

  function openNext(): void {
    const id = collectionId()
    const target = next.value
    if (id === null || !target) return
    void router.push({
      name: 'ComicReader',
      params: { id: target.id },
      query: { collection: String(id) },
    })
  }

  function backToCollection(): boolean {
    const id = collectionId()
    if (id === null) return false
    void router.push(`/collections/${id}`)
    return true
  }

  watch(collectionId, () => void load())
  onMounted(() => void load())

  return {
    entries,
    loading,
    position,
    active,
    count,
    next,
    atLast,
    load,
    openNext,
    backToCollection,
  }
}
