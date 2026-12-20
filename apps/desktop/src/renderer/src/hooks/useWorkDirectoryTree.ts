/** 工作目录文件树：按资源懒加载、手动刷新。 */
import { ref, toValue, watch, type MaybeRefOrGetter } from 'vue'
import { getWorkTree, type WorkTree } from '@/infrastructure/http/workbench'

export type { WorkTree, WorkTreeEntry } from '@/infrastructure/http/workbench'

export function useWorkDirectoryTree(resourceId: MaybeRefOrGetter<number | null | undefined>) {
  const tree = ref<WorkTree | null>(null)
  const loading = ref(false)
  const error = ref('')

  async function load(id: number): Promise<void> {
    loading.value = true
    error.value = ''
    try {
      tree.value = await getWorkTree(id)
    } catch {
      tree.value = null
      error.value = 'load failed'
    } finally {
      loading.value = false
    }
  }

  watch(
    () => toValue(resourceId),
    (id) => {
      if (id == null || id <= 0) {
        tree.value = null
        return
      }
      void load(id)
    },
    { immediate: true },
  )

  return { tree, loading, error, load }
}
