import { computed, onMounted, ref } from 'vue'
import {
  fixLibraryHealth,
  getHealthIssues,
  getLibraryHealth,
  listDuplicateTitles,
  openHealthFolder,
  reprocessHealth,
  type DuplicateTitleGroup,
  type HealthCheck,
  type HealthFixResult,
  type HealthIssue,
  type HealthReport,
  type ReprocessResult,
} from '@/infrastructure/http/health'
import { mapHttpError } from '@/application/notify/mapHttpError'
import { t } from '@/i18n'
import type { ResourceType } from '@/domain'

/** 库健康页数据：只读报告 + 类型过滤。 */
export function useLibraryHealth() {
  const loading = ref(false)
  const error = ref('')
  const report = ref<HealthReport | null>(null)
  const typeFilter = ref<ResourceType | ''>('')
  const fixing = ref('')
  const fixingResult = ref<HealthFixResult | null>(null)
  const issues = ref<HealthIssue[]>([])

  const total = computed(() => report.value?.total ?? 0)
  const checks = computed<HealthCheck[]>(() => report.value?.checks ?? [])
  const hasProblems = computed(() => checks.value.some((check) => check.count > 0))

  async function load(): Promise<void> {
    loading.value = true
    error.value = ''
    try {
      report.value = await getLibraryHealth(typeFilter.value)
    } catch (err) {
      const mapped = mapHttpError(err, t('libraryHealth' /* i18n: 库健康 */))
      error.value = mapped.description ?? mapped.title
    } finally {
      loading.value = false
    }
  }

  async function fix(key: string, resourceIds?: number[]): Promise<HealthFixResult | null> {
    fixing.value = key
    try {
      const result = await fixLibraryHealth(key, resourceIds)
      fixingResult.value = result
      await load()
      return result
    } catch (err) {
      const mapped = mapHttpError(err, t('libraryHealth' /* i18n: 库健康 */))
      error.value = mapped.description ?? mapped.title
      return null
    } finally {
      fixing.value = ''
    }
  }

  async function loadIssues(key: string): Promise<void> {
    try {
      issues.value = (await getHealthIssues(key)).items
    } catch (err) {
      const mapped = mapHttpError(err, t('libraryHealth' /* i18n: 库健康 */))
      error.value = mapped.description ?? mapped.title
    }
  }

  async function reprocess(limit = 50): Promise<ReprocessResult | null> {
    try {
      const result = await reprocessHealth(limit)
      await load()
      return result
    } catch (err) {
      const mapped = mapHttpError(err, t('libraryHealth' /* i18n: 库健康 */))
      error.value = mapped.description ?? mapped.title
      return null
    }
  }

  async function duplicates(): Promise<DuplicateTitleGroup[]> {
    try {
      return await listDuplicateTitles()
    } catch (err) {
      const mapped = mapHttpError(err, t('libraryHealth' /* i18n: 库健康 */))
      error.value = mapped.description ?? mapped.title
      return []
    }
  }

  async function openFolder(resourceId: number): Promise<boolean> {
    try {
      return await openHealthFolder(resourceId)
    } catch {
      return false
    }
  }

  onMounted(load)
  return {
    loading,
    error,
    report,
    typeFilter,
    total,
    checks,
    hasProblems,
    fixing,
    fixingResult,
    issues,
    fix,
    loadIssues,
    reprocess,
    duplicates,
    openFolder,
    load,
  }
}
