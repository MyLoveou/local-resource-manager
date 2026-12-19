/**
 * 侧栏分区可见性（设置 → 界面，持久化到本地）
 *
 * 规则：只影响入口（侧栏 / 首页模块 / 导入类型 / 直达路由），
 * 不改资源与 API；首页 `/` 不可隐藏。
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { TYPE_PROFILES } from '@/domain/libraryTypes'
import { migrateVisibilityStorage, VISIBILITY_SCHEMA_VERSION } from '@/domain/visibility'

const STORAGE_KEY = 'sectionVisibility'
try {
  // 2026-12-20：旧默认隐藏 ['av','game','model'] 会连带隐藏导入选项；在 store
  // 首次水合前把「旧默认」迁移为全部可见（用户自定义隐藏项保留）。
  if (typeof localStorage !== 'undefined') {
    const raw = localStorage.getItem(STORAGE_KEY)
    const migrated = migrateVisibilityStorage(raw)
    if (migrated.changed && migrated.value != null)
      localStorage.setItem(STORAGE_KEY, migrated.value)
  }
} catch (error) {
  console.warn('读取分区可见性设置失败', error)
}

export const useSectionVisibilityStore = defineStore(
  'sectionVisibility',
  () => {
    /** 被用户关闭的资源类型（ResourceType，只存类型名；默认全部显示） */
    const hiddenTypes = ref<string[]>([])
    const visibilitySchema = ref<number>(VISIBILITY_SCHEMA_VERSION)

    const hiddenSections = computed(() => hiddenTypes.value.map((type) => `/library/${type}`))

    function isTypeVisible(type: string): boolean {
      return !hiddenTypes.value.includes(type)
    }

    function setTypeVisible(type: string, visible: boolean): void {
      const next = new Set(hiddenTypes.value)
      if (visible) next.delete(type)
      else next.add(type)
      hiddenTypes.value = [...next]
    }

    /** 路由 path 是否属于被关闭的分区（精确命中或子路径前缀） */
    function isPathHidden(path: string): boolean {
      if (!path || path === '/') return false
      const candidate = path.startsWith('/library/') ? `/${path.split('/')[2] ?? ''}` : path
      return hiddenSections.value.some((key) => {
        if (!key || key === '/') return false
        const section = key.endsWith('/') ? key.slice(0, -1) : key
        return candidate === section || candidate.startsWith(`${section}/`)
      })
    }

    /** 资源类型开关列表（设置页用） */
    const typeOptions = computed(() =>
      TYPE_PROFILES.filter((profile) => profile.type !== 'work_directory').map((profile) => ({
        type: profile.type,
        label: profile.label,
      })),
    )

    function reset(): void {
      hiddenTypes.value = []
    }

    return {
      hiddenTypes,
      visibilitySchema,
      hiddenSections,
      typeOptions,
      isTypeVisible,
      setTypeVisible,
      isPathHidden,
      reset,
    }
  },
  { persist: { pick: ['hiddenTypes', 'visibilitySchema'] } },
)
