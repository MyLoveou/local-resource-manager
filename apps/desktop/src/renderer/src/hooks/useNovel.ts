/** 小说阅读：加载目录与章节。 */
import { ref } from 'vue'
import { getNovel, type NovelBook } from '@/infrastructure/http/novels'
import { mapHttpError } from '@/application/notify/mapHttpError'

export type { NovelChapter } from '@/infrastructure/http/novels'

export function useNovel() {
  const book = ref<NovelBook | null>(null)
  const loading = ref(true)
  const error = ref('')

  async function load(resourceId: number): Promise<void> {
    loading.value = true
    error.value = ''
    try {
      book.value = await getNovel(resourceId)
    } catch (caught) {
      error.value = mapHttpError(caught).description ?? ''
    } finally {
      loading.value = false
    }
  }

  return { book, loading, error, load }
}
