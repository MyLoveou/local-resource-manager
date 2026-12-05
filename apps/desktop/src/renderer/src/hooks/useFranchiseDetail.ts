/**
 * 通用系列详情：成员加载、添加、移除、排序、重命名、删除�? */
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { notify } from '@/application/notify'
import {
  addFranchiseItem,
  deleteFranchise,
  getFranchise,
  patchFranchise,
  removeFranchiseItem,
  reorderFranchiseItems,
} from '@/infrastructure/http/franchises'
import type { Franchise, FranchiseItem } from '@/infrastructure/http/franchises'

export type { FranchiseItem }
import { getResources } from '@/infrastructure/http/resources'
import type { Resource } from '@/domain'
import { t } from '@/i18n'

export function useFranchiseDetail(id: number) {
  const router = useRouter()
  const franchise = ref<Franchise | null>(null)
  const loading = ref(false)
  const busy = ref(false)
  const items = computed(() => franchise.value?.items ?? [])

  async function load(): Promise<void> {
    loading.value = true
    try {
      franchise.value = await getFranchise(id)
    } catch (error) {
      notify.fromError(error, { context: t('loadFranchise' /* i18n: 读取系列 */) })
    } finally {
      loading.value = false
    }
  }

  async function add(resourceId: number): Promise<void> {
    busy.value = true
    try {
      await addFranchiseItem(id, resourceId)
      await load()
    } catch (error) {
      notify.fromError(error, { context: t('addFranchiseItem' /* i18n: 加入系列 */) })
    } finally {
      busy.value = false
    }
  }

  async function remove(item: FranchiseItem): Promise<void> {
    busy.value = true
    try {
      await removeFranchiseItem(id, item.resourceId)
      await load()
    } catch (error) {
      notify.fromError(error, { context: t('removeFranchiseItem' /* i18n: 移出系列 */) })
    } finally {
      busy.value = false
    }
  }

  async function move(item: FranchiseItem, direction: 'up' | 'down'): Promise<void> {
    const ids = items.value.map((entry) => entry.resourceId)
    const index = ids.indexOf(item.resourceId)
    const target = direction === 'up' ? index - 1 : index + 1
    if (index < 0 || target < 0 || target >= ids.length) return
    ;[ids[index], ids[target]] = [ids[target], ids[index]]
    busy.value = true
    try {
      franchise.value = await reorderFranchiseItems(id, ids)
    } catch (error) {
      notify.fromError(error, { context: t('reorderFranchise' /* i18n: 调整顺序 */) })
    } finally {
      busy.value = false
    }
  }

  async function rename(name: string): Promise<void> {
    const value = name.trim()
    if (!value || value === franchise.value?.name) return
    try {
      franchise.value = await patchFranchise(id, { name: value })
    } catch (error) {
      notify.fromError(error, { context: t('renameFranchise' /* i18n: 重命名系列 */) })
    }
  }

  async function removeFranchise(): Promise<void> {
    const ok = await notify.confirm({
      content: t('deleteFranchiseConfirm' /* i18n: 删除这个系列？只删系列，不会删除作品。 */),
      title: t('deleteFranchise' /* i18n: 删除系列 */),
    })
    if (!ok) return
    try {
      await deleteFranchise(id)
      await router.push('/franchises')
    } catch (error) {
      notify.fromError(error, { context: t('deleteFranchise' /* i18n: 删除系列 */) })
    }
  }

  async function searchResources(query: string): Promise<Resource[]> {
    const page = await getResources({ q: query.trim(), limit: 20 })
    return page.items.filter((row): row is Resource => !('cardType' in row))
  }

  onMounted(() => {
    void load()
  })

  return {
    franchise,
    items,
    loading,
    busy,
    add,
    remove,
    move,
    rename,
    removeFranchise,
    searchResources,
    load,
  }
}
