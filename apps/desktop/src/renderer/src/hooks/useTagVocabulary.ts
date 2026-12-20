/** 标签词表统计/删除与单标签详情的用例状态。 */
import { computed, onMounted, ref, watch, type WatchSource, toValue } from 'vue'
import { notify } from '@/application/notify'
import { useLibraryStore } from '@/application/stores/library'
import { deleteUnusedTag, getTagStats, type TagUsage } from '@/infrastructure/http'
import { t } from '@/i18n'

export type { TagUsage }

export function useTagStats() {
  const library = useLibraryStore()
  const tags = ref<TagUsage[]>([])
  const loading = ref(false)
  const error = ref('')
  const deletingId = ref<number | null>(null)

  async function load(): Promise<void> {
    loading.value = true
    error.value = ''
    try {
      tags.value = await getTagStats()
    } catch (cause) {
      error.value = t('tagStatsLoadFailed' /* i18n: 加载标签统计失败 */)
      console.error(cause)
    } finally {
      loading.value = false
    }
  }

  async function removeTag(id: number): Promise<void> {
    if (deletingId.value !== null) return
    deletingId.value = id
    try {
      await deleteUnusedTag(id)
      tags.value = tags.value.filter((tag) => tag.id !== id)
      library.invalidate({ tags: true })
      notify.toast.success(t('tagDeleted' /* i18n: 标签已删除 */))
    } catch (cause) {
      notify.toast.error(t('tagDeleteFailed' /* i18n: 删除标签失败 */))
      console.error(cause)
      await load()
    } finally {
      deletingId.value = null
    }
  }

  onMounted(() => void load())

  return { tags, loading, error, deletingId, removeTag }
}

export function useTagDetail(tagId: WatchSource<number | null>) {
  const tag = ref<TagUsage | null>(null)
  const loaded = ref(false)
  const error = ref('')
  const tagIds = computed(() => (tag.value ? [tag.value.id] : []))

  async function load(): Promise<void> {
    const wanted = toValue(tagId)
    tag.value = null
    error.value = ''
    loaded.value = false
    if (wanted === null) {
      loaded.value = true
      return
    }
    try {
      const stats = await getTagStats()
      if (wanted !== toValue(tagId)) return
      tag.value = stats.find((item) => item.id === wanted) ?? null
    } catch (cause) {
      if (wanted !== toValue(tagId)) return
      error.value = t('tagStatsLoadFailed' /* i18n: 加载标签统计失败 */)
      console.error(cause)
    } finally {
      if (wanted === toValue(tagId)) loaded.value = true
    }
  }

  watch(tagId, () => void load(), { immediate: true })

  return { tag, loaded, error, tagIds }
}
