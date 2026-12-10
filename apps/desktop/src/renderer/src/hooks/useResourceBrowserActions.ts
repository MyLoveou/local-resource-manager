import type { Ref } from 'vue'
import type { Router } from 'vue-router'
import {
  isCollectionCard,
  isSeriesResourceType,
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

  function handleCardOpen(itemId: number | undefined): void {
    if (itemId === undefined) return
    const item = options.items.value.find((row) => row.id === itemId)
    if (!item) return
    if (options.batchMode.value) {
      options.selection.toggle(itemId)
      return
    }
    activateItem(item)
  }

  return { handleCardClick, handleCardOpen, openSeriesPage }
}
