import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { notify } from '@/application/notify'
import { useAIStore } from '@/application/stores/ai'
import { useUpdateStore } from '@/application/stores/update'
import {
  cancelTask,
  listTasks,
  retryTask,
  taskKindLabel,
  type TaskItem,
} from '@/infrastructure/http/tasks'
import { t } from '@/i18n'

const ACTIVE = new Set(['queued', 'running'])
const NEEDS_ATTENTION = new Set(['failed', 'interrupted'])

export function useTaskActivity() {
  const update = useUpdateStore()
  const ai = useAIStore()
  const backend = ref<TaskItem[]>([])
  const active = computed(() => {
    const tasks = backend.value.filter((task) => ACTIVE.has(task.state))
    const aiJob = ai.job
    if (ai.jobActive && aiJob && !tasks.some((task) => task.id === `ai:${aiJob.kind}`)) {
      tasks.unshift({
        id: `ai:${aiJob.kind}`,
        kind: `ai_${aiJob.kind}`,
        state: aiJob.status,
        phase: aiJob.status,
        title: aiJob.message || aiJob.kind,
        percent: aiJob.percent,
        done: aiJob.done,
        total: aiJob.total,
        unit: 'items',
        attempts: 0,
        failed: 0,
        cancelable: true,
        cancelRequested: false,
        retryable: false,
      } as TaskItem)
    }
    const status = update.status
    if (status.phase === 'downloading') {
      tasks.unshift({
        id: 'desktop-update',
        kind: 'update',
        state: 'running',
        phase: status.phase,
        title: t('applicationUpdateTask' /* i18n: 应用更新 */),
        percent: status.percent,
        done: status.transferred ?? 0,
        total: status.total ?? 0,
        unit: 'bytes',
        attempts: 0,
        failed: 0,
        cancelable: false,
        cancelRequested: false,
        retryable: false,
      })
    }
    return tasks
  })
  const failed = computed(() =>
    backend.value.filter((task) => NEEDS_ATTENTION.has(task.state) || task.retryable).slice(0, 5),
  )
  let timer: number | undefined
  let loading = false
  const cancellingId = ref('')
  const retryingId = ref('')

  async function load(): Promise<void> {
    if (loading) return
    loading = true
    try {
      backend.value = await listTasks()
    } catch {
      // Retain the last snapshot while the backend reconnects.
    } finally {
      loading = false
    }
  }

  async function cancel(id: string): Promise<void> {
    cancellingId.value = id
    try {
      await cancelTask(id)
      notify.toast.success(t('cancellationRequested' /* i18n: 已请求取消 */))
      await load()
    } catch (error) {
      notify.toast.error(
        error instanceof Error ? error.message : t('cancelFailed' /* i18n: 取消失败 */),
      )
    } finally {
      cancellingId.value = ''
    }
  }

  async function retry(id: string): Promise<void> {
    retryingId.value = id
    try {
      await retryTask(id)
      await load()
    } catch (error) {
      notify.fromError(error)
    } finally {
      retryingId.value = ''
    }
  }

  onMounted(() => {
    void load()
    timer = window.setInterval(load, 2000)
  })
  onBeforeUnmount(() => window.clearInterval(timer))
  return { active, failed, load, cancel, retry, cancellingId, retryingId, taskKindLabel }
}
