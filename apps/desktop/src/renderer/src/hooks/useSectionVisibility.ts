import { useSectionVisibilityStore } from '@/application/stores/sectionVisibility'

/**
 * 界面层访问"分区可见性"设置的入口。
 *
 * 分层边界要求 views / components 不直接依赖 application/stores，统一从这里取。
 */
export function useSectionVisibility() {
  return useSectionVisibilityStore()
}
