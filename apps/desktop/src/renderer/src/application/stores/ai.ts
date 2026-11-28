import { t } from '@/i18n'
import { computed, onScopeDispose, ref } from 'vue'
import { defineStore } from 'pinia'
import {
  analyzeAIImages,
  clearAIJobs,
  pullVLMModel,
  buildAIIndex,
  getAIJob,
  getAIJobs,
  getAIPerformance,
  getAISuggestions,
  getAIStatus,
  getVLMRuntime,
  installAIModel,
  installAnimeTagger,
  removeAIFeedback,
  searchAI,
  sendAIFeedback,
  selectOllamaBinary,
  selectVLMModel,
  startOllamaRuntime,
  updateAIPerformance,
  type AIJob,
  type AIPerformance,
  type AISearchResult,
  type AIStatus,
  type AISuggestionItem,
  type AIVLMRuntime,
} from '@/infrastructure/http'
export const useAIStore = defineStore('ai', () => {
  const status = ref<AIStatus | null>(null)
  const job = ref<AIJob | null>(null)
  const jobHistory = ref<AIJob[]>([])
  const suggestions = ref<AISuggestionItem[]>([])
  const suggestionsLoading = ref(false)
  const suggestionsLoadingMore = ref(false)
  const suggestionsHasMore = ref(false)
  const results = ref<AISearchResult | null>(null)
  const vlmRuntime = ref<AIVLMRuntime | null>(null)
  const performance = ref<AIPerformance | null>(null)
  const performanceSaving = ref(false)
  const recentQueries = ref<string[]>(loadRecentQueries())
  const loading = ref(false)
  const searching = ref(false)
  const error = ref('')
  let timer: ReturnType<typeof setTimeout> | null = null
  let searchRequest = 0
  const modelInstalled = computed(() => status.value?.model.installed === true)
  const indexed = computed(() => status.value?.indexed ?? 0)
  const total = computed(() => status.value?.total ?? 0)
  const pendingIndex = computed(() => Math.max(0, total.value - indexed.value))
  const canSearch = computed(() => modelInstalled.value && indexed.value > 0)
  const jobActive = computed(
    () => job.value?.status === 'queued' || job.value?.status === 'running',
  )
  const selectedVLMModel = computed(() => status.value?.captionModel ?? '')
  const vlmModelDetails = computed(() => status.value?.vlmModelDetails ?? [])
  function loadRecentQueries(): string[] {
    try {
      const raw = localStorage.getItem('ai:recent-queries')
      const value = raw ? JSON.parse(raw) : []
      return Array.isArray(value)
        ? value.filter((item) => typeof item === 'string').slice(0, 12)
        : []
    } catch {
      return []
    }
  }
  function rememberQuery(query: string): void {
    const value = query.trim()
    if (!value) return
    recentQueries.value = [value, ...recentQueries.value.filter((item) => item !== value)].slice(
      0,
      12,
    )
    try {
      localStorage.setItem('ai:recent-queries', JSON.stringify(recentQueries.value))
    } catch {
      // ignore local storage failures
    }
  }
  function clearRecentQueries(): void {
    recentQueries.value = []
    try {
      localStorage.removeItem('ai:recent-queries')
    } catch {
      // ignore local storage failures
    }
  }
  function stopPolling(): void {
    if (timer) {
      clearTimeout(timer)
      timer = null
    }
  }
  async function clearJobHistory(): Promise<void> {
    error.value = ''
    try {
      await clearAIJobs()
      jobHistory.value = []
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('fc0ffbc30e43da71')
    }
  }
  async function refreshSuggestions(): Promise<void> {
    suggestionsLoading.value = true
    try {
      suggestions.value = await getAISuggestions(60, 0)
      suggestionsHasMore.value = suggestions.value.length >= 60
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('7f3818302ee9f160')
    } finally {
      suggestionsLoading.value = false
    }
  }
  async function loadMoreSuggestions(): Promise<void> {
    if (suggestionsLoadingMore.value || !suggestionsHasMore.value) return
    suggestionsLoadingMore.value = true
    try {
      const next = await getAISuggestions(60, suggestions.value.length)
      suggestions.value = [...suggestions.value, ...next]
      suggestionsHasMore.value = next.length >= 60
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('7f3818302ee9f160')
    } finally {
      suggestionsLoadingMore.value = false
    }
  }
  async function refreshVLMRuntime(): Promise<void> {
    try {
      vlmRuntime.value = await getVLMRuntime()
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('82c87717394effdd')
    }
  }
  async function refreshPerformance(): Promise<void> {
    try {
      performance.value = await getAIPerformance()
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('5f45c6b8965de14e')
    }
  }
  async function savePerformance(payload: {
    mode?: AIPerformance['mode']
    manual?: number
  }): Promise<void> {
    performanceSaving.value = true
    try {
      performance.value = await updateAIPerformance(payload)
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('7daf24e52f3b5e1e')
    } finally {
      performanceSaving.value = false
    }
  }
  async function selectOllama(path: string): Promise<void> {
    error.value = ''
    try {
      vlmRuntime.value = await selectOllamaBinary(path)
      await refresh()
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('b1c6d7fc3db33af4')
    }
  }
  async function startOllama(): Promise<void> {
    error.value = ''
    try {
      vlmRuntime.value = await startOllamaRuntime()
      await refresh()
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('c448ed4f308a2849')
    }
  }
  async function refreshJobs(): Promise<void> {
    try {
      jobHistory.value = await getAIJobs(20)
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('caf7baa31d64fab4')
    }
  }
  async function refresh(): Promise<void> {
    loading.value = true
    try {
      status.value = await getAIStatus()
      error.value = ''
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('e2c914fa4773c538')
    } finally {
      loading.value = false
    }
  }
  async function track(jobId: string): Promise<void> {
    stopPolling()
    try {
      const next = await getAIJob(jobId)
      job.value = next
      if (next.status === 'queued' || next.status === 'running') {
        timer = setTimeout(() => void track(jobId), 800)
        return
      }
      if (next.status === 'error') error.value = next.message || t('f627cd90279a9268')
      await refresh()
      await refreshJobs()
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('b90540c9fa97a44b')
      await refresh()
    }
  }
  async function installModel(): Promise<void> {
    error.value = ''
    results.value = null
    try {
      job.value = await installAIModel()
      await track(job.value.id)
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('74469a5fe4fd3d6b')
    }
  }
  async function installAnime(): Promise<void> {
    error.value = ''
    try {
      job.value = await installAnimeTagger()
      await track(job.value.id)
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('c72a2d949d86ad57')
    }
  }
  async function buildIndex(full = false): Promise<void> {
    error.value = ''
    results.value = null
    try {
      job.value = await buildAIIndex(full)
      await track(job.value.id)
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('280038f7e310529a')
    }
  }
  async function pullVLM(model: string): Promise<void> {
    error.value = ''
    try {
      job.value = await pullVLMModel(model)
      await track(job.value.id)
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('4bc786ff4d50c780')
    }
  }
  async function analyze(resourceIds?: number[], onlyPending = true): Promise<void> {
    error.value = ''
    try {
      job.value = await analyzeAIImages(resourceIds, onlyPending)
      await track(job.value.id)
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('f779afdfe1780b5e')
    }
  }
  async function selectVLM(model: string): Promise<void> {
    error.value = ''
    try {
      status.value = await selectVLMModel(model)
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('4568f766803e8677')
    }
  }
  async function feedback(
    queryText: string,
    resourceId: number,
    action: 'relevant' | 'irrelevant',
    score?: number,
    position?: number,
  ): Promise<void> {
    try {
      await sendAIFeedback({
        query: queryText,
        resourceId,
        action,
        score,
        position,
      })
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('ce58ac2bc6d092ff')
      throw err
    }
  }
  async function removeFeedback(queryText: string, resourceId: number): Promise<void> {
    try {
      await removeAIFeedback({
        query: queryText,
        resourceId,
      })
    } catch (err) {
      error.value = err instanceof Error ? err.message : t('14dd11886adebedf')
      throw err
    }
  }
  async function search(query: string, limit = 30, minScore = 0): Promise<void> {
    const q = query.trim()
    const request = ++searchRequest
    if (!q) {
      results.value = null
      searching.value = false
      return
    }
    if (jobActive.value) {
      error.value = t('147c552b92d4b000')
      return
    }
    searching.value = true
    error.value = ''
    try {
      const result = await searchAI(q, limit, minScore)
      if (request !== searchRequest) return
      results.value = result
      rememberQuery(q)
    } catch (err) {
      if (request !== searchRequest) return
      results.value = null
      error.value = err instanceof Error ? err.message : t('6c712a5ed235c757')
    } finally {
      if (request === searchRequest) searching.value = false
    }
  }
  function clearResults(): void {
    searchRequest += 1
    searching.value = false
    results.value = null
  }
  onScopeDispose(stopPolling)
  return {
    status,
    job,
    jobHistory,
    suggestions,
    suggestionsLoading,
    suggestionsLoadingMore,
    suggestionsHasMore,
    recentQueries,
    results,
    vlmRuntime,
    performance,
    performanceSaving,
    loading,
    searching,
    error,
    modelInstalled,
    indexed,
    total,
    pendingIndex,
    canSearch,
    jobActive,
    selectedVLMModel,
    vlmModelDetails,
    refresh,
    refreshJobs,
    refreshSuggestions,
    loadMoreSuggestions,
    refreshVLMRuntime,
    refreshPerformance,
    savePerformance,
    clearJobHistory,
    installModel,
    installAnime,
    buildIndex,
    feedback,
    removeFeedback,
    analyze,
    selectVLM,
    selectOllama,
    startOllama,
    pullVLM,
    search,
    clearRecentQueries,
    clearResults,
    stopPolling,
  }
})
