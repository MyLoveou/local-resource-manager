/**
 * 覆盖层播放/预览资源：按 id 拉取详情（丢弃过期响应），挑主文件并解析成可访问 URL。
 *
 * 四个覆盖层只有「选哪个文件当播放源」不同：视频优先 currentFileId，
 * 图片在不能内联播放的格式上回退 PREVIEW，其余取 PRIMARY。
 */
import { computed, ref, toValue, watch, type MaybeRefOrGetter } from 'vue'
import { FILE_ROLE, type Resource, type ResourceFile } from '@/domain'
import { getResource, resolveLibraryMediaUrl } from '@/infrastructure/http'

export interface PlayerResourceOptions {
  /** 主文件不能内联播放时，是否回退到 PREVIEW 文件（图片查看器用） */
  previewFallback?: (primary: ResourceFile | undefined) => boolean
}

export function usePlayerResource(
  id: MaybeRefOrGetter<number | null>,
  visible: MaybeRefOrGetter<boolean>,
  options: PlayerResourceOptions = {},
) {
  const current = ref<Resource | null>(null)
  const loading = ref(false)

  watch(
    () => [toValue(visible), toValue(id)] as const,
    async ([open, resourceId]) => {
      if (!open || resourceId == null) {
        current.value = null
        loading.value = false
        return
      }
      if (current.value?.id !== resourceId) current.value = null
      loading.value = true
      try {
        const row = await getResource(resourceId)
        if (toValue(visible) && toValue(id) === resourceId) current.value = row
      } catch {
        if (toValue(id) === resourceId) current.value = null
      } finally {
        if (toValue(id) === resourceId) loading.value = false
      }
    },
    { immediate: true },
  )

  const primaryFile = computed<ResourceFile | undefined>(() => {
    const files = current.value?.files ?? []
    return files.find((file) => file.role === FILE_ROLE.PRIMARY) ?? files[0]
  })

  const src = computed(() => {
    if (toValue(id) == null || !toValue(visible)) return ''
    if (options.previewFallback?.(primaryFile.value)) {
      const files = current.value?.files ?? []
      const preview = files.find((file) => file.role === FILE_ROLE.PREVIEW)
      if (preview?.contentUrl) return resolveLibraryMediaUrl(preview.contentUrl)
    }
    return resolveLibraryMediaUrl(primaryFile.value?.contentUrl ?? '')
  })

  return { current, loading, src, primaryFile }
}
