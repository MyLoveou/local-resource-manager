import { ref, watch } from 'vue'

import { notify } from '@/application/notify'
import { t } from '@/i18n'
import { getWorkConfig, putWorkConfig, type WorkConfig } from '@/infrastructure/http/workbench'

export function useWorkProject(resourceId: () => number | null | undefined) {
  const config = ref<WorkConfig | null>(null)
  const loading = ref(false)
  const busy = ref(false)
  const error = ref('')

  async function load(): Promise<void> {
    const id = resourceId()
    if (id == null) return
    loading.value = true
    error.value = ''
    try {
      config.value = await getWorkConfig(id)
    } catch (caught) {
      error.value = t('workProjectLoadFailed' /* i18n: 项目配置读取失败 */)
      notify.fromError(caught, { context: t('workProjectTitle' /* i18n: 项目状态 */) })
    } finally {
      loading.value = false
    }
  }

  async function save(next: Omit<WorkConfig, 'resourceId'>): Promise<boolean> {
    const id = resourceId()
    if (id == null) return false
    busy.value = true
    try {
      config.value = await putWorkConfig(id, next)
      notify.toast.success(t('workProjectSaved' /* i18n: 项目状态已保存 */))
      return true
    } catch (caught) {
      notify.fromError(caught, { context: t('saveWorkProject' /* i18n: 保存项目状态 */) })
      return false
    } finally {
      busy.value = false
    }
  }

  watch(resourceId, () => void load(), { immediate: true })

  return { config, loading, busy, error, load, save }
}
