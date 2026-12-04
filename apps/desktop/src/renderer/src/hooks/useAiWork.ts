import { onUnmounted, ref } from 'vue'
import { getAIJob, type AIJob } from '@/infrastructure/http/ai'

export function useAiWork() {
  const job = ref<AIJob | null>(null)
  let disposed = false
  onUnmounted(() => {
    disposed = true
  })

  async function follow(start: () => Promise<AIJob>): Promise<boolean> {
    let current = await start()
    job.value = current
    while (!disposed && (current.status === 'queued' || current.status === 'running')) {
      await new Promise((resolve) => setTimeout(resolve, 700))
      if (disposed) return false
      current = await getAIJob(current.id)
      job.value = current
    }
    if (current.status === 'error') throw new Error(current.message)
    return !disposed
  }
  return { job, follow }
}
