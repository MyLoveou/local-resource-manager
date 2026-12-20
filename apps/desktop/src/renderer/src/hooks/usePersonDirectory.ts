/**
 * 扮演者目录页：列表取数、类型标题与封面地址解析。
 *
 * 与 useCharacterDirectory 对称，页面只保留搜索框、编辑器开关与路由跳转。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { notify } from '@/application/notify'
import { listPersons, resolveLibraryMediaUrl } from '@/infrastructure/http'
import { profileFor } from '@/domain'
import type { Person } from '@/domain'
import type { ResourceType } from '@/domain/resource'
import { t } from '@/i18n'

export function usePersonDirectory() {
  const route = useRoute()
  const persons = ref<Person[]>([])
  const q = ref('')
  const loading = ref(false)
  const type = computed(() => (typeof route.params.type === 'string' ? route.params.type : ''))
  const heading = computed(() => {
    const label = type.value ? profileFor(type.value as ResourceType)?.label : undefined
    return label ? `${label} · ${t('actors' /* i18n: 扮演者 */)}` : t('actors' /* i18n: 扮演者 */)
  })

  async function load(): Promise<void> {
    loading.value = true
    try {
      persons.value = await listPersons(q.value.trim() || undefined, type.value || undefined)
    } catch (error) {
      notify.fromError(error, {
        context: t('loadCosplayers' /* i18n: 读取扮演者 */),
      })
    } finally {
      loading.value = false
    }
  }

  watch(type, () => void load())
  onMounted(() => void load())

  return { persons, q, loading, type, heading, load, resolveLibraryMediaUrl }
}
