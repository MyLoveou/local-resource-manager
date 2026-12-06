import { watch, type Ref } from 'vue'
import type { Resource } from '@/domain/resource'

export function useInfoPanelSelection(
  selectedId: Ref<number | null>,
  resource: Ref<Resource | null>,
) {
  let generation = 0
  watch(selectedId, () => generation++, { flush: 'sync' })

  return function captureSelection() {
    const id = selectedId.value
    const row = resource.value
    if (id === null || row?.id !== id) return undefined
    const started = generation
    return {
      id,
      resource: row,
      isCurrent: () => generation === started && resource.value?.id === id,
    }
  }
}

export type CaptureInfoPanelSelection = ReturnType<typeof useInfoPanelSelection>
