/**
 * 合集列表页：加载、新建与合集变更刷新。
 *
 * 页面只保留模板与输入框；HTTP 调用、路由跳转和 library store 失效都收在这里，
 * 避免 views/Collections 直接依赖 infrastructure 与 stores。
 */
import { onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { notify } from '@/application/notify'
import { useLibraryStore } from '@/application/stores/library'
import { useViewOptionsStore } from '@/application/stores/viewOptions'
import { createCollection, listCollections } from '@/infrastructure/http/collections'
import type { Collection, CollectionRuleSort, ResourceType } from '@/domain'
import { t } from '@/i18n'

export function useCollectionList() {
  const router = useRouter()
  const library = useLibraryStore()
  const viewOptions = useViewOptionsStore()
  const collections = ref<Collection[]>([])
  const newTitle = ref('')
  const loading = ref(false)
  const busy = ref(false)
  const smartOpen = ref(false)
  const smartTitle = ref('')
  const smartQuery = ref('')
  const smartType = ref<ResourceType | null>(null)
  const smartSort = ref<CollectionRuleSort>('createdAt')

  async function load(): Promise<void> {
    loading.value = true
    try {
      collections.value = await listCollections()
    } catch (error) {
      notify.fromError(error, {
        context: t('loadCollections' /* i18n: 读取合集 */),
      })
    } finally {
      loading.value = false
    }
  }

  async function submit(): Promise<void> {
    const title = newTitle.value.trim()
    if (!title) return
    busy.value = true
    try {
      const created = await createCollection({ title })
      library.invalidate({
        collections: true,
        home: true,
      })
      newTitle.value = ''
      await router.push(`/collections/${created.id}`)
    } catch (error) {
      notify.fromError(error, {
        context: t('newCollection' /* i18n: 新建合集 */),
      })
    } finally {
      busy.value = false
    }
  }

  async function submitSmart(): Promise<void> {
    const title = smartTitle.value.trim()
    if (!title || (!smartQuery.value.trim() && !smartType.value)) return
    busy.value = true
    try {
      const created = await createCollection({
        title,
        rule: {
          q: smartQuery.value.trim() || null,
          type: smartType.value,
          tagIds: [],
          categoryIds: [],
          sort: smartSort.value,
        },
      })
      library.invalidate({ collections: true, home: true })
      smartOpen.value = false
      smartTitle.value = ''
      smartQuery.value = ''
      smartType.value = null
      await router.push(`/collections/${created.id}`)
    } catch (error) {
      notify.fromError(error, {
        context: t('newCollection' /* i18n: 新建合集 */),
      })
    } finally {
      busy.value = false
    }
  }

  function open(id: number): void {
    void router.push(`/collections/${id}`)
  }

  watch(
    () => library.collectionsRevision,
    () => {
      void load()
    },
  )
  onMounted(() => {
    void load()
  })

  return {
    collections,
    newTitle,
    loading,
    busy,
    viewOptions,
    load,
    submit,
    open,
    smartOpen,
    smartTitle,
    smartQuery,
    smartType,
    smartSort,
    submitSmart,
  }
}
