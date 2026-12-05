/**
 * 搜索页 route → store 的单向恢复。
 *
 * 搜索词唯一真源仍在 browseQuery store；页面不再直接依赖 store，
 * 只拿同步后的 `q` 决定是否渲染结果区。
 */
import { computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useBrowseQueryStore } from '@/application/stores/browseQuery'

export function useSearchQuerySync() {
  const route = useRoute()
  const browse = useBrowseQueryStore()
  const q = computed(() => browse.q.trim())

  watch(
    () => route.query.q,
    (value) => {
      const next = String(value ?? '')
      if (next !== browse.q) browse.setQuery(next)
    },
    { immediate: true },
  )

  return { q, setQuery: browse.setQuery }
}
