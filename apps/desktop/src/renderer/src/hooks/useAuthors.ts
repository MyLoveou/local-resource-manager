/** 作者页数据：查询与类型过滤。 */
import { ref } from 'vue'

import { listAuthors, type AuthorSummary } from '@/infrastructure/http/authors'
import type { ResourceType } from '@/domain'

export function useAuthors() {
  const authors = ref<AuthorSummary[]>([])
  const loading = ref(false)
  const error = ref('')
  const query = ref('')
  const typeFilter = ref<ResourceType | ''>('')

  async function load(): Promise<void> {
    loading.value = true
    error.value = ''
    try {
      authors.value = await listAuthors(query.value.trim(), typeFilter.value)
    } catch {
      error.value = 'load-failed'
    } finally {
      loading.value = false
    }
  }

  function search(): void {
    void load()
  }

  return { authors, loading, error, query, typeFilter, load, search }
}
