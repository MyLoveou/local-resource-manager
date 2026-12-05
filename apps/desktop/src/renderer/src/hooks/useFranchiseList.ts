/**
 * 通用系列列表页：加载、新建、删除。
 */
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { notify } from '@/application/notify'
import { createFranchise, deleteFranchise, listFranchises } from '@/infrastructure/http/franchises'
import type { Franchise } from '@/infrastructure/http/franchises'
import { t } from '@/i18n'

export function useFranchiseList() {
  const router = useRouter()
  const franchises = ref<Franchise[]>([])
  const newName = ref('')
  const loading = ref(false)
  const busy = ref(false)

  async function load(): Promise<void> {
    loading.value = true
    try {
      franchises.value = await listFranchises()
    } catch (error) {
      notify.fromError(error, { context: t('loadFranchises' /* i18n: 读取系列 */) })
    } finally {
      loading.value = false
    }
  }

  async function submit(): Promise<void> {
    const name = newName.value.trim()
    if (!name) return
    busy.value = true
    try {
      const created = await createFranchise({ name })
      newName.value = ''
      if (created.id != null) await router.push(`/franchises/${created.id}`)
    } catch (error) {
      notify.fromError(error, { context: t('newFranchise' /* i18n: 新建系列 */) })
    } finally {
      busy.value = false
    }
  }

  async function remove(item: Franchise): Promise<void> {
    if (item.id == null) return
    const ok = await notify.confirm({
      content: t('deleteFranchiseConfirm' /* i18n: 删除这个系列？只删系列，不会删除作品。 */),
      title: t('deleteFranchise' /* i18n: 删除系列 */),
    })
    if (!ok) return
    try {
      await deleteFranchise(item.id)
      await load()
    } catch (error) {
      notify.fromError(error, { context: t('deleteFranchise' /* i18n: 删除系列 */) })
    }
  }

  function open(id: number): void {
    void router.push(`/franchises/${id}`)
  }

  onMounted(() => {
    void load()
  })

  return { franchises, newName, loading, busy, submit, remove, open, load }
}
