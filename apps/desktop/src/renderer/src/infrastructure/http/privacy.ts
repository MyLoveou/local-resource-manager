/**
 * 隐私库端点（infrastructure/http · 后端 /library/privacy）
 *
 * 隐私库不是独立存储：锁定态下后端在浏览/搜索/统计等查询里过滤掉
 * `private=1` 的资源，解锁后它们回到原库原位置。
 */
import client from './client'

/** 隐私库状态（与后端 PrivacyState 对齐） */
export interface PrivacyState {
  /** 是否已设置密码 */
  configured: boolean
  /** 当前是否处于解锁态（进程内，超时自动锁定） */
  unlocked: boolean
  /** 解锁到期时间（ISO 8601，未解锁为 null） */
  unlockedUntil: string | null
  /** 空闲自动锁定的分钟数 */
  idleMinutes: number
}

export async function getPrivacyState(): Promise<PrivacyState> {
  const { data } = await client.get<PrivacyState>('/library/privacy')
  return data
}

/** 首次设置或修改密码（已设置时必须提供当前密码）；成功后立即解锁 */
export async function setPrivacyPassword(
  password: string,
  currentPassword?: string,
): Promise<PrivacyState> {
  const { data } = await client.post<PrivacyState>('/library/privacy/password', {
    password,
    ...(currentPassword ? { currentPassword } : {}),
  })
  return data
}

export async function unlockPrivacy(password: string): Promise<PrivacyState> {
  const { data } = await client.post<PrivacyState>('/library/privacy/unlock', { password })
  return data
}

export async function lockPrivacy(): Promise<PrivacyState> {
  const { data } = await client.post<PrivacyState>('/library/privacy/lock')
  return data
}
