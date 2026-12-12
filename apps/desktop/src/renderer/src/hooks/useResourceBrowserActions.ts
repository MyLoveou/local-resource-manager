import type { Ref } from 'vue'
import type { Router } from 'vue-router'
import {
  isCollectionCard,
  isSeriesResourceType,
  resolveSelectionIntent,
  type CollectionCardData,
  type Resource,
  type ResourceType,
} from '@/domain'
import { openResource, type ResourceOpenOptions } from '@/infrastructure/consume/consumeResource'

type BrowserItem = Resource | CollectionCardData

interface BrowserSelection {
  select: (id: number) => void
  toggle: (id: number) => void
  selectRange: (orderedIds: number[], toId: number) => void
}

interface BrowserActionsOptions {
  items: Ref<BrowserItem[]>
  batchMode: Ref<boolean>
  selectedId: Ref<number | null>
  selectableIds: Ref<number[]>
  selection: BrowserSelection
  router: Router
  playlistFor: (type: ResourceType) => number[]
  pagerFor: (type: ResourceType) => ResourceOpenOptions['pager']
}

export function useResourceBrowserActions(options: BrowserActionsOptions) {
  function openSeriesPage(itemId: number | undefined): boolean {
    const item = options.items.value.find((row) => row.id === itemId)
    if (!item || isCollectionCard(item)) return false
    if (!isSeriesResourceType(item.type)) return false
    void options.router.push(`/series/${itemId}`)
    return true
  }

  function activateItem(item: BrowserItem): void {
    if (isCollectionCard(item)) {
      void options.router.push(`/collections/${item.id}`)
      return
    }
    if (openSeriesPage(item.id)) return
    void openResource(item, {
      playlist: options.playlistFor(item.type),
      pager: options.pagerFor(item.type),
    })
  }

  function handleCardClick(event: MouseEvent, itemId: number | undefined): void {
    if (itemId === undefined) return
    const item = options.items.value.find((row) => row.id === itemId)
    if (item && isCollectionCard(item)) {
      void options.router.push(`/collections/${item.id}`)
      return
    }
    if (options.batchMode.value) {
      if (event.shiftKey) {
        options.selection.selectRange(options.selectableIds.value, itemId)
      } else {
        options.selection.toggle(itemId)
      }
      return
    }
    if (options.selectedId.value === itemId) {
      if (item) activateItem(item)
      return
    }
    options.selection.select(itemId)
  }

  /**
   * 键盘激活（Enter/Space）。无修饰键 = 打开；Shift/Ctrl-Cmd = 与鼠标一致的多选。
   * 批处理模式下 Enter/Space 等价于鼠标单击（Shift 范围、其余切换），不再打开。
   */
  function handleCardOpen(itemId: number | undefined, event?: KeyboardEvent): void {
    if (itemId === undefined) return
    const item = options.items.value.find((row) => row.id === itemId)
    if (!item) return
    if (options.batchMode.value) {
      if (event?.shiftKey) {
        options.selection.selectRange(options.selectableIds.value, itemId)
      } else {
        options.selection.toggle(itemId)
      }
      return
    }
    const intent = resolveSelectionIntent(event)
    if (intent === 'toggle') {
      options.selection.toggle(itemId)
      return
    }
    if (intent === 'range') {
      options.selection.selectRange(options.selectableIds.value, itemId)
      return
    }
    activateItem(item)
  }

  /** 照片瓦片（PhotoRow）的键盘多选意图：与鼠标 ctrl/shift 点击同一套 store 调用 */
  function handleSelectIntent(intent: 'toggle' | 'range', itemId: number): void {
    if (intent === 'toggle') {
      options.selection.toggle(itemId)
      return
    }
    options.selection.selectRange(options.selectableIds.value, itemId)
  }

  return { handleCardClick, handleCardOpen, handleSelectIntent, openSeriesPage }
}
