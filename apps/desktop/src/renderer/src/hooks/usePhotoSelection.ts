/** 照片时间线的选择状态：照片视图是单选，键盘 Shift/Ctrl 激活只做选中（与鼠标一致）。 */
import { computed } from 'vue'
import { useSelectionStore } from '@/application/stores/selection'

export function usePhotoSelection() {
  const selection = useSelectionStore()
  const selectedId = computed(() => selection.selectedId)

  function selectPhoto(id: number): void {
    selection.select(id)
  }

  /** 键盘 Shift/Ctrl 激活：照片视图本身是单选，与鼠标 ctrl/shift 点击行为一致 */
  function onSelectIntent(_intent: 'toggle' | 'range', id: number): void {
    selectPhoto(id)
  }

  return { selectedId, selectPhoto, onSelectIntent }
}
