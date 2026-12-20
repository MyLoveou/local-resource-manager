/**
 * 角色目录页：列表取数、类型标题与封面地址解析。
 *
 * 页面只保留搜索框、编辑器开关与路由跳转；HTTP 调用收在这里，
 * 不再让 views/Characters 依赖 infrastructure。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { notify } from '@/application/notify'
import { listCharacters, resolveLibraryMediaUrl } from '@/infrastructure/http'
import { profileFor } from '@/domain'
import type { Character } from '@/domain'
import type { ResourceType } from '@/domain/resource'
import { t } from '@/i18n'

export function useCharacterDirectory() {
  const route = useRoute()
  const characters = ref<Character[]>([])
  const q = ref('')
  const loading = ref(false)
  const type = computed(() => (typeof route.params.type === 'string' ? route.params.type : ''))
  const heading = computed(() => {
    const label = type.value ? profileFor(type.value as ResourceType)?.label : undefined
    return label
      ? `${label} · ${t('characters' /* i18n: 角色 */)}`
      : t('characters' /* i18n: 角色 */)
  })

  async function load(): Promise<void> {
    loading.value = true
    try {
      characters.value = await listCharacters(
        q.value.trim() || undefined,
        undefined,
        type.value || undefined,
      )
    } catch (error) {
      notify.fromError(error, {
        context: t('loadCharacter' /* i18n: 读取角色 */),
      })
    } finally {
      loading.value = false
    }
  }

  watch(type, () => void load())
  onMounted(() => {
    void load()
  })

  return { characters, q, loading, type, heading, load, resolveLibraryMediaUrl }
}
