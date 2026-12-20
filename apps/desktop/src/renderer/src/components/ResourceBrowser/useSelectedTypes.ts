import { watch, type Ref } from 'vue'
import type { CollectionCardData, Resource } from '@/domain'
import { isCollectionCard } from '@/domain'
type ShellBatchStore = { setSelectedTypes: (types: Resource['type'][]) => void }

/**
 * 把当前列表中「被选中且能读到类型」的资源类型同步到批量条，
 * 供 BatchBar 按类型做动作门控（混排页不再固定按 image 处理）。
 */
export function useSelectedTypes(
  selectedIds: Ref<number[]>,
  items: Ref<(Resource | CollectionCardData)[]>,
  shellBatch: ShellBatchStore,
): void {
  watch(
    [selectedIds, items],
    () => {
      const chosen = new Set(selectedIds.value)
      const types = new Set<Resource['type']>()
      for (const item of items.value) {
        if (item.id !== undefined && chosen.has(item.id) && !isCollectionCard(item)) {
          types.add(item.type)
        }
      }
      shellBatch.setSelectedTypes([...types])
    },
    { immediate: true },
  )
}
