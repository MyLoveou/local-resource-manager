import { t } from '@/i18n'
/**
 * 导入向导：选类型 → 选文件/目录 → 轮询后端 job。
 */
import { computed, ref } from 'vue'
import {
  createImport,
  getCategoryTree,
  getImportJob,
  getTags,
  invalidateTags,
  previewImport,
} from '@/infrastructure/http'
import type { ImportPreview } from '@/infrastructure/http'
import type { ImportJob, ImportSourceKind } from '@/infrastructure/http'
import { cancelTask } from '@/infrastructure/http/tasks'
import { useLibraryStore } from '@/application/stores/library'
import {
  ENABLED_IMPORT_TYPES,
  IMPORT_POLL_INTERVAL_MS,
  SourceKind,
  fileFilterForResourceType,
  DEFAULT_IMPORT_SOURCE_KIND,
  allowsFileSource,
  profileFor,
  flattenCategoryTree,
  type StorageKind,
} from '@/domain'
import type { ResourceType } from '@/domain'
import { photoViewScopeFor } from '@/domain/capabilities'
export { ENABLED_IMPORT_TYPES }
export type { ImportPreview }

/** 外部入口（如首页空态）打开导入向导时可选地预选类型并跳到来源步骤。 */
export interface ImportOpenOptions {
  type?: ResourceType
  sourceKind?: ImportSourceKind
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}
export function useLibraryImport() {
  const library = useLibraryStore()
  const visible = ref(false)
  const step = ref<'type' | 'source' | 'progress'>('type')
  const resourceType = ref<ResourceType>('image')
  const sourceKind = ref<ImportSourceKind>(SourceKind.FILE)
  const storageKind = ref<StorageKind>('owned')
  const timelineVisible = ref(true)
  const mapVisible = ref(true)
  const supportsPhotoViews = computed(() => photoViewScopeFor(resourceType.value) !== undefined)
  const categoryIds = ref<number[]>([])
  const tagIds = ref<number[]>([])
  const categoryOptions = ref<
    {
      label: string
      value: number
    }[]
  >([])
  const tagOptions = ref<
    {
      label: string
      value: number
    }[]
  >([])
  const tagNamesById = ref(new Map<number, string>())
  const job = ref<ImportJob | null>(null)
  const busy = ref(false)
  const cancelling = ref(false)
  const preview = ref<ImportPreview | null>(null)
  const previewPath = ref('')
  const needsPlan = computed(() => profileFor(resourceType.value)?.ingestKind === 'series')
  const picking = ref(false)
  const errorMessage = ref('')
  const allowsMultipleStorage = computed(
    () => (profileFor(resourceType.value)?.allowedStorage.length ?? 1) > 1,
  )
  function open(options?: ImportOpenOptions): void {
    visible.value = true
    step.value = 'type'
    job.value = null
    preview.value = null
    previewPath.value = ''
    errorMessage.value = ''
    categoryIds.value = []
    tagIds.value = []
    timelineVisible.value = true
    mapVisible.value = true
    busy.value = false
    if (options?.type) resourceType.value = options.type
    if (options?.sourceKind) {
      // goSource 会按类型重置来源；这里按调用方要求覆盖为目录来源。
      goSource()
      sourceKind.value = options.sourceKind
    }
  }
  function close(): void {
    if (busy.value) return
    visible.value = false
  }
  async function loadMeta(): Promise<void> {
    try {
      const [tree, tags] = await Promise.all([
        getCategoryTree(resourceType.value),
        getTags(resourceType.value),
      ])
      categoryOptions.value = flattenCategoryTree(tree).map((node) => ({
        label: node.name,
        value: node.id,
      }))
      tagOptions.value = tags.flatMap((tag) =>
        tag.id === undefined
          ? []
          : [
              {
                label: tag.name,
                value: tag.id,
              },
            ],
      )
      tagNamesById.value = new Map(
        tags.flatMap((tag) => (tag.id === undefined ? [] : [[tag.id, tag.name] as const])),
      )
    } catch (error) {
      console.error(error)
    }
  }
  function goSource(): void {
    const profile = profileFor(resourceType.value)
    sourceKind.value = DEFAULT_IMPORT_SOURCE_KIND[resourceType.value]
    storageKind.value = profile?.defaultStorage ?? 'owned'
    step.value = 'source'
    preview.value = null
    previewPath.value = ''
    void loadMeta()
  }
  async function pickAndImport(): Promise<void> {
    if (busy.value || picking.value) return
    if (needsPlan.value) {
      if (preview.value?.planId && previewPath.value) {
        await submitImport([previewPath.value], preview.value.planId)
      } else {
        await previewStructure()
      }
      return
    }
    picking.value = true
    errorMessage.value = ''
    const filter = fileFilterForResourceType(resourceType.value)
    if (!filter) {
      errorMessage.value = t('unsupportedResourceType' /* i18n: 不支持的资源类型 */)
      picking.value = false
      return
    }
    let paths: string[]
    try {
      const pickers: Record<SourceKind, () => Promise<string[]>> = {
        [SourceKind.FILE]: async () => (await window.electron.selectFiles([filter])) ?? [],
        [SourceKind.DIRECTORY]: async () => {
          const dir = await window.electron.selectDirectory()
          return dir ? [dir] : []
        },
      }
      paths = await pickers[sourceKind.value]()
      if (paths.length === 0) return
    } catch {
      errorMessage.value = t('failedToOpenFilePicker' /* i18n: 无法打开文件选择框 */)
      step.value = 'progress'
      return
    } finally {
      picking.value = false
    }
    await submitImport(paths)
  }

  async function submitImport(paths: string[], planId?: string): Promise<void> {
    busy.value = true
    step.value = 'progress'
    try {
      const created = await createImport({
        type: resourceType.value,
        sourceKind: sourceKind.value,
        storageKind: storageKind.value,
        timelineVisible: supportsPhotoViews.value && !timelineVisible.value ? false : undefined,
        mapVisible: supportsPhotoViews.value && !mapVisible.value ? false : undefined,
        categoryIds: categoryIds.value.length ? categoryIds.value : undefined,
        tagNames: tagIds.value.length
          ? tagIds.value.flatMap((id) => {
              const name = tagNamesById.value.get(id)
              return name ? [name] : []
            })
          : undefined,
        paths,
        planId,
      })
      let current = await getImportJob(created.jobId)
      job.value = current
      while (current.status === 'queued' || current.status === 'running') {
        await sleep(IMPORT_POLL_INTERVAL_MS)
        current = await getImportJob(created.jobId)
        job.value = current
      }
      if (current.status === 'done' || current.status === 'cancelled') {
        invalidateTags()
        library.invalidate({
          resources: [resourceType.value],
          categories: [resourceType.value],
          tags: true,
          home: true,
        })
      } else {
        errorMessage.value = current.error || t('importFailed' /* i18n: 导入失败 */)
      }
    } catch (err) {
      const status = (
        err as {
          response?: {
            status?: number
            data?: {
              message?: string
              data?: { message: string; files?: string[] } | null
            }
          }
        }
      ).response
      const detail = status?.data?.data
      if (detail?.message) {
        preview.value = null
        step.value = 'source'
        errorMessage.value = [detail.message, ...(detail.files ?? [])].join('\n')
      } else if (status?.status === 409) {
        if (planId) step.value = 'source'
        errorMessage.value = t('importingPleaseWait' /* i18n: 正在导入，请稍候 */)
      } else {
        errorMessage.value = status?.data?.message || t('importFailed' /* i18n: 导入失败 */)
      }
    } finally {
      busy.value = false
      cancelling.value = false
    }
  }

  async function cancelImport(): Promise<void> {
    if (!job.value?.taskId || !job.value.cancelable || cancelling.value) return
    cancelling.value = true
    errorMessage.value = ''
    try {
      await cancelTask(job.value.taskId)
    } catch (error) {
      errorMessage.value =
        error instanceof Error ? error.message : t('cancelFailed' /* i18n: 取消失败 */)
      cancelling.value = false
    }
  }

  /** 预览：只算结构，不写盘。番剧/AV 的整目录导入才有意义。 */
  async function previewStructure(): Promise<void> {
    if (busy.value || picking.value) return
    busy.value = true
    errorMessage.value = ''
    try {
      const dir = await window.electron.selectDirectory()
      if (!dir) return
      preview.value = null
      previewPath.value = dir
      preview.value = await previewImport({
        type: resourceType.value,
        path: dir,
      })
    } catch (err) {
      errorMessage.value =
        err instanceof Error ? err.message : t('previewFailed' /* i18n: 预览失败 */)
      preview.value = null
    } finally {
      busy.value = false
    }
  }
  return {
    visible,
    step,
    resourceType,
    sourceKind,
    storageKind,
    timelineVisible,
    mapVisible,
    supportsPhotoViews,
    categoryIds,
    tagIds,
    categoryOptions,
    tagOptions,
    job,
    busy,
    cancelling,
    cancelImport,
    errorMessage,
    allowsFileSource,
    allowsMultipleStorage,
    open,
    close,
    goSource,
    pickAndImport,
    preview,
    previewPath,
    needsPlan,
    previewStructure,
  }
}
