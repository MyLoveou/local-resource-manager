import { computed, onMounted, ref } from 'vue'
import { getLibraryHealth, type HealthCheck, type HealthReport } from '@/infrastructure/http/health'
import { mapHttpError } from '@/application/notify/mapHttpError'
import { t } from '@/i18n'
import type { ResourceType } from '@/domain'

/** 库健康页数据：只读报告 + 类型过滤。 */
export function useLibraryHealth() {
  const loading = ref(false)
  const error = ref('')
  const report = ref<HealthReport | null>(null)
  const typeFilter = ref<ResourceType | ''>('')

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

  onMounted(load)
  return { loading, error, report, typeFilter, total, checks, hasProblems, load }
}
