import { useLibraryStore } from '@/application/stores/library'
import { usePrivacyStore } from '@/application/stores/privacy'

/**
 * 隐私库页面的组合入口：隐私状态 + 锁定/解锁后需要失效的列表范围。
 *
 * 分层边界要求 views 不直接依赖 application/stores，页面通过 hook 取用。
 */
export function usePrivacyVault() {
  const privacy = usePrivacyStore()
  const library = useLibraryStore()

  /** 解锁 / 锁定都会改变各库可见资源，通知所有列表重拉。 */
  function refreshLibraries(): void {
    library.invalidate({
      resources: true,
      home: true,
      categories: true,
      collections: true,
      tags: true,
    })
  }

  return { privacy, refreshLibraries }
}
