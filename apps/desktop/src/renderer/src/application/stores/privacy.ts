/**
 * 隐私库解锁状态（后端进程内状态镜像）
 *
 * 密码哈希与解锁状态都在后端：前端只缓存状态用于菜单/按钮显隐。
 * 解锁有 30 分钟空闲超时，后端重启即回到锁定态。
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import {
  getPrivacyState,
  lockPrivacy,
  setPrivacyPassword,
  unlockPrivacy,
  type PrivacyState,
} from '@/infrastructure/http'

export const usePrivacyStore = defineStore('privacy', () => {
  const configured = ref(false)
  const unlocked = ref(false)
  const unlockedUntil = ref<string | null>(null)
  const idleMinutes = ref(30)
  /** 至少成功拉取过一次状态（避免启动瞬间把已配置的库当成未配置） */
  const checked = ref(false)

  const locked = computed(() => configured.value && !unlocked.value)

  function apply(next: PrivacyState): void {
    configured.value = next.configured
    unlocked.value = next.unlocked
    unlockedUntil.value = next.unlockedUntil
    idleMinutes.value = next.idleMinutes
    checked.value = true
  }

  /** 拉取状态；后端未就绪时保持默认值，不抛错 */
  async function refresh(): Promise<void> {
    try {
      apply(await getPrivacyState())
    } catch {
      checked.value = true
    }
  }

  async function unlock(password: string): Promise<void> {
    apply(await unlockPrivacy(password))
  }

  async function lock(): Promise<void> {
    apply(await lockPrivacy())
  }

  async function changePassword(password: string, currentPassword?: string): Promise<void> {
    apply(await setPrivacyPassword(password, currentPassword))
  }

  /** 窗口隐藏（最小化 / 收进托盘 / 切到其他虚拟桌面）时立即锁定，等价于旧隐私库的隐藏即锁 */
  function bindAutoLock(): () => void {
    const handler = (): void => {
      if (document.visibilityState !== 'hidden' || !unlocked.value) return
      void lock().catch(() => undefined)
    }
    document.addEventListener('visibilitychange', handler)
    return () => document.removeEventListener('visibilitychange', handler)
  }

  return {
    configured,
    unlocked,
    unlockedUntil,
    idleMinutes,
    checked,
    locked,
    apply,
    refresh,
    unlock,
    lock,
    changePassword,
    bindAutoLock,
  }
})
