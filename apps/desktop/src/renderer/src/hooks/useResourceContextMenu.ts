/** 资源浏览器右键菜单：状态、定位、动作分流与清理。 */
import { computed, ref, type Ref } from 'vue'
import { notify } from '@/application/notify'
import { useLibraryStore } from '@/application/stores/library'
import { useResourceEditIntentStore } from '@/application/stores/resourceIntent'
import { useSelectionStore } from '@/application/stores/selection'
import { isCollectionCard, type CollectionCardData, type Resource } from '@/domain'
import {
  resourceMenuActions,
  shouldSelectOnContextMenu,
  type ContextMenuItem,
  type ResourceMenuAction,
} from '@/domain/resourceContextMenu'
import { useResourceHandle } from '@/hooks/useResourceHandle'
import { revealInFolder, revealablePath } from '@/infrastructure/shell/openLibraryFile'
import { t } from '@/i18n'

interface ResourceContextMenuOptions {
  items: Ref<(Resource | CollectionCardData)[]>
  isTrash: () => boolean
  isPrivate: () => boolean
  batchMode: Ref<boolean>
  /** 复用卡片既有的激活逻辑（含剧集跳转、播放器播放队列）。 */
  openItem: (itemId: number) => void
}

function labelFor(action: ResourceMenuAction): string {
  if (action === 'open') return t('open' /* i18n: 打开 */)
  if (action === 'reveal') return t('openFileLocation' /* i18n: 打开所在位置 */)
  if (action === 'edit') return t('edit' /* i18n: 编辑 */)
  if (action === 'trash') return t('moveToTrash' /* i18n: 移到回收站 */)
  if (action === 'restore') return t('restore' /* i18n: 恢复 */)
  return t('deletePermanently' /* i18n: 彻底删除 */)
}

export function useResourceContextMenu(options: ResourceContextMenuOptions) {
  const selection = useSelectionStore()
  const library = useLibraryStore()
  const editIntent = useResourceEditIntentStore()
  const { deleteResource, restoreResource, purgeResource } = useResourceHandle()
  const menuOpen = ref(false)
  const menuX = ref(0)
  const menuY = ref(0)
  const target = ref<Resource | null>(null)
  const actions = ref<ResourceMenuAction[]>([])
  let trigger: HTMLElement | null = null
  let acting = false

  const menuItems = computed<ContextMenuItem[]>(() =>
    actions.value.map((key) => ({
      key,
      label: labelFor(key),
      disabled: key === 'reveal' && revealablePath(target.value) === null,
      danger: key === 'trash' || key === 'purge',
    })),
  )

  function closeContextMenu(): void {
    if (!menuOpen.value) return
    menuOpen.value = false
    actions.value = []
    target.value = null
    const previous = trigger
    trigger = null
    if (previous?.isConnected) previous.focus({ preventScroll: true })
  }

  function openContextMenu(event: MouseEvent, itemId: number): void {
    const item = options.items.value.find((row) => row.id === itemId)
    if (!item) return
    event.preventDefault()
    if (isCollectionCard(item)) return
    const nextActions = resourceMenuActions({
      isCollection: false,
      isTrash: options.isTrash(),
      isPrivate: options.isPrivate(),
      batchMode: options.batchMode.value,
    })
    if (nextActions.length === 0) return
    if (shouldSelectOnContextMenu(selection.selectedId, itemId)) selection.select(itemId)
    trigger = event.target instanceof Element ? event.target.closest<HTMLElement>('button') : null
    let x = event.clientX
    let y = event.clientY
    // 键盘菜单键触发的 contextmenu 常无指针坐标，退回到触发卡片附近。
    if (x === 0 && y === 0 && trigger) {
      const rect = trigger.getBoundingClientRect()
      x = rect.left + Math.min(24, rect.width / 2)
      y = rect.top + Math.min(24, rect.height / 2)
    }
    target.value = item
    actions.value = nextActions
    menuX.value = x
    menuY.value = y
    menuOpen.value = true
  }

  function clearIfCurrent(itemId: number): void {
    if (selection.selectedId === itemId) selection.clear()
  }

  async function runMenuItem(
    action: ResourceMenuAction,
    row: Resource,
    itemId: number,
  ): Promise<void> {
    if (action === 'reveal') {
      const message = await revealInFolder(row)
      if (message) notify.toast.error(message)
      return
    }
    if (action === 'trash') {
      const confirmed = await notify.confirm({
        level: 'warning',
        title: t('moveToTrash' /* i18n: 移到回收站 */),
        content: t('hardcodedAConfirmMoveToTrashBody' /* i18n: 资源会进入回收站，之后仍可恢复。 */),
        positiveText: t('confirm' /* i18n: 确认 */),
        negativeText: t('cancel' /* i18n: 取消 */),
      })
      if (!confirmed) return
      await deleteResource(itemId)
      library.invalidate({
        resources: [row.type],
        categories: [row.type],
        collections: true,
        home: true,
      })
      clearIfCurrent(itemId)
      return
    }
    if (action === 'restore') {
      const confirmed = await notify.confirm({
        level: 'warning',
        title: t('restore' /* i18n: 恢复 */),
        content: t('hardcodedAConfirmRestoreBody' /* i18n: 从回收站恢复这个资源。 */),
        positiveText: t('confirm' /* i18n: 确认 */),
        negativeText: t('cancel' /* i18n: 取消 */),
      })
      if (!confirmed) return
      await restoreResource(itemId)
      library.invalidate({
        resources: true,
        categories: true,
        collections: true,
        home: true,
      })
      clearIfCurrent(itemId)
      return
    }
    if (action === 'purge') {
      const confirmed = await notify.confirm({
        level: 'error',
        title: t('deletePermanently' /* i18n: 彻底删除 */),
        content: t('hardcodedAConfirmPurgeBody' /* i18n: 彻底删除会移除库内文件，且不可撤销。 */),
        positiveText: t('deletePermanently' /* i18n: 彻底删除 */),
        negativeText: t('cancel' /* i18n: 取消 */),
      })
      if (!confirmed) return
      await purgeResource(itemId)
      library.invalidate({
        resources: true,
        categories: true,
        collections: true,
        home: true,
      })
      clearIfCurrent(itemId)
    }
  }

  async function onContextMenuSelect(key: string): Promise<void> {
    const action = key as ResourceMenuAction
    const row = target.value
    const itemId = row?.id
    closeContextMenu()
    if (!row || itemId == null) return
    if (action === 'open') {
      options.openItem(itemId)
      return
    }
    if (action === 'edit') {
      if (selection.selectedId !== itemId) selection.select(itemId)
      editIntent.requestEdit(itemId)
      return
    }
    if (acting) return
    acting = true
    try {
      await runMenuItem(action, row, itemId)
    } catch (error) {
      const key =
        action === 'trash'
          ? t('deleteFailed' /* i18n: 删除失败 */)
          : action === 'restore'
            ? t('restoreFailed' /* i18n: 恢复失败 */)
            : action === 'purge'
              ? t('permanentDeleteFailed' /* i18n: 彻底删除失败 */)
              : t('failedToOpen' /* i18n: 打开失败 */)
      notify.toast.error(key)
      console.error(error)
    } finally {
      acting = false
    }
  }

  return {
    menuOpen,
    menuX,
    menuY,
    menuItems,
    openContextMenu,
    closeContextMenu,
    onContextMenuSelect,
  }
}
