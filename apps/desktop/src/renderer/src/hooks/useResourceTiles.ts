/** 资源列表 → Card/VirtualGrid 与 JustifiedMediaGrid 的展示数据映射。 */
import { computed, type Ref } from 'vue'
import { t } from '@/i18n'
import { resolveCardImageUrl } from '@/infrastructure/http'
import { isCollectionCard, type CollectionCardData, type PhotoTile, type Resource } from '@/domain'
import { photoViewScopeFor } from '@/domain/capabilities'

export function useResourceTiles(items: Ref<(Resource | CollectionCardData)[]>) {
  const justifiedTiles = computed<PhotoTile[]>(() =>
    items.value.flatMap((item) => {
      if (item.id === undefined || isCollectionCard(item)) return []
      const primary = item.files?.find((file) => file.role === 'primary')
      return [
        {
          id: item.id,
          title: item.title,
          kind: photoViewScopeFor(item.type) ?? 'image',
          width: primary?.width ?? null,
          height: primary?.height ?? null,
          duration: primary?.duration ?? null,
          thumbnailPath: item.thumbnailPath ?? null,
          takenAt: primary?.exifTakenAt ?? null,
        },
      ]
    }),
  )

  const gridItems = computed(() =>
    items.value.flatMap((item) => {
      if (item.id === undefined) return []
      if (isCollectionCard(item)) {
        return [
          {
            id: item.id,
            title: item.title,
            coverUrl: resolveCardImageUrl(item),
            badge: t('collectionName1' /* i18n: 合集 · {name1} */, { name1: item.memberCount }),
            selectable: false,
          },
        ]
      }
      return [
        {
          id: item.id,
          title: item.title,
          coverUrl: resolveCardImageUrl(item),
          badge: item.scrapePending ? t('candidates' /* i18n: 候选 */) : undefined,
        },
      ]
    }),
  )

  return { justifiedTiles, gridItems }
}
