import { usePrivacyStore } from '@/application/stores/privacy'

/**
 * 界面层访问隐私库状态的入口。
 *
 * 分层边界要求 views / components 不直接依赖 application/stores，统一从这里取。
 */
export function usePrivacy() {
  return usePrivacyStore()
}
