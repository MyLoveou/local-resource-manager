import { computed, onMounted, onUnmounted, ref, type Ref } from 'vue'
import { FILE_ROLE, type Resource } from '@/domain'
import { useLibraryStore } from '@/application/stores/library'
import { batchResources, resolveLibraryMediaUrl } from '@/infrastructure/http'
import {
  getAIJob,
  inspectAIImage,
  runAIImageAction,
  type ImageAICapability,
  type ImageAIResult,
} from '@/infrastructure/http/ai'
import { t } from '@/i18n'

export function useImageInspection(resource: Ref<Resource>, onTagsApplied: () => void) {
  const library = useLibraryStore()
  const id = computed(() => resource.value.id)
  const results = ref<ImageAIResult[]>([])
  const error = ref('')
  const loading = ref(false)
  const running = ref<ImageAICapability | null>(null)
  const applying = ref(false)
  const selectedTags = ref<string[]>([])
  const focusedLine = ref<number | null>(null)
  const usePreview = ref(false)
  const appliedTags = computed(() => new Set(resource.value.tags?.map((tag) => tag.name)))
  const imageUrl = computed(() => {
    const role = usePreview.value ? FILE_ROLE.PREVIEW : FILE_ROLE.PRIMARY
    return resolveLibraryMediaUrl(
      resource.value.files?.find((file) => file.role === role)?.contentUrl,
    )
  })
  let disposed = false
  onMounted(refresh)
  onUnmounted(() => {
    disposed = true
  })

  function errorText(cause: unknown): string {
    return cause instanceof Error
      ? cause.message
      : t('imageAnalysisRequestFailed' /* i18n: 图片分析请求失败 */)
  }

  async function refresh(): Promise<void> {
    if (id.value == null || loading.value) return
    loading.value = true
    error.value = ''
    try {
      results.value = await inspectAIImage(id.value)
    } catch (cause) {
      error.value = errorText(cause)
    } finally {
      loading.value = false
    }
  }

  async function run(capability: ImageAICapability): Promise<void> {
    if (id.value == null || running.value) return
    running.value = capability
    error.value = ''
    try {
      let job = await runAIImageAction(id.value, capability)
      while (!disposed && (job.status === 'queued' || job.status === 'running')) {
        await new Promise((resolve) => setTimeout(resolve, 800))
        if (!disposed) job = await getAIJob(job.id)
      }
      if (disposed) return
      if (capability === 'tags') selectedTags.value = []
      if (capability === 'ocr') focusedLine.value = null
      await refresh()
      if (job.status === 'error') error.value = job.message
    } catch (cause) {
      error.value = errorText(cause)
    } finally {
      running.value = null
    }
  }

  function toggleTag(tag: string, checked: boolean): void {
    selectedTags.value = checked
      ? [...selectedTags.value, tag]
      : selectedTags.value.filter((name) => name !== tag)
  }

  async function applyTags(): Promise<void> {
    if (id.value == null || !selectedTags.value.length) return
    applying.value = true
    error.value = ''
    try {
      const result = await batchResources('add_tags', [id.value], selectedTags.value)
      if (result.failed.length) {
        error.value = result.failed[0]?.message || t('failedToApplyTags' /* i18n: 应用标签失败 */)
        return
      }
      selectedTags.value = []
      library.invalidate({ resources: [resource.value.type], tags: true })
      onTagsApplied()
    } catch (cause) {
      error.value = errorText(cause)
    } finally {
      applying.value = false
    }
  }
  return {
    id,
    results,
    error,
    loading,
    running,
    applying,
    selectedTags,
    focusedLine,
    usePreview,
    appliedTags,
    imageUrl,
    refresh,
    run,
    toggleTag,
    applyTags,
  }
}
