/**
 * 分区可见性纯函数。隐藏清单来自 sectionVisibility store（设置 → 界面可改）。
 * 规则：命中菜单/路由/导入/首页；只影响入口，不改资源与 API。
 * 首页 `/` 不可隐藏；未知 path 忽略。
 */

/**
 * 2026-12-20：AV/游戏/模型已完成关闭缺口，默认全部可见（导入向导可见）。
 * 旧版本默认隐藏 `['av','game','model']`（更早还含 comic）；旧版状态升级时
 * 只把「曾经默认隐藏」的这些类型放出来，用户隐藏的其他类型继续保留。
 */
export const VISIBILITY_SCHEMA_VERSION = 2
export const LEGACY_DEFAULT_HIDDEN_TYPES: readonly (readonly string[])[] = [
  ['av', 'game', 'model'],
  ['av', 'comic', 'game', 'model'],
]

export interface VisibilityState {
  hiddenTypes: string[]
  visibilitySchema: number
}

export function defaultVisibilityState(): VisibilityState {
  return { hiddenTypes: [], visibilitySchema: VISIBILITY_SCHEMA_VERSION }
}

export function migrateVisibilityState(raw: unknown): { state: VisibilityState; changed: boolean } {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw))
    return { state: defaultVisibilityState(), changed: true }
  const row = raw as { hiddenTypes?: unknown; visibilitySchema?: unknown }
  const hidden = Array.isArray(row.hiddenTypes)
    ? [...new Set(row.hiddenTypes.filter((item): item is string => typeof item === 'string'))]
    : []
  const version = typeof row.visibilitySchema === 'number' ? row.visibilitySchema : 0
  if (version >= VISIBILITY_SCHEMA_VERSION) {
    return { state: { hiddenTypes: hidden, visibilitySchema: version }, changed: false }
  }
  const oldDefault = new Set(LEGACY_DEFAULT_HIDDEN_TYPES.flat())
  const nextHidden = hidden.filter((type) => !oldDefault.has(type))
  return {
    state: { hiddenTypes: nextHidden, visibilitySchema: VISIBILITY_SCHEMA_VERSION },
    changed: nextHidden.join('\0') !== hidden.join('\0') || version !== VISIBILITY_SCHEMA_VERSION,
  }
}

/** 迁移 pinia-plugin-persistedstate 存的 JSON 字符串；解析失败保持原值。 */
export function migrateVisibilityStorage(raw: string | null): {
  value: string | null
  changed: boolean
} {
  if (raw == null) return { value: raw, changed: false }
  try {
    const parsed: unknown = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      return { value: raw, changed: false }
    }
    const result = migrateVisibilityState(parsed)
    if (!result.changed) return { value: raw, changed: false }
    return {
      value: JSON.stringify({ ...(parsed as Record<string, unknown>), ...result.state }),
      changed: true,
    }
  } catch {
    return { value: raw, changed: false }
  }
}

/** 路由 path 是否命中隐藏分区（精确命中或子路径前缀）。 */
export function isSectionHidden(path: string, hiddenSections: readonly string[]): boolean {
  if (!path || path === '/') return false
  const candidate = path.startsWith('/library/') ? `/${path.split('/')[2] ?? ''}` : path
  return hiddenSections.some((key) => {
    if (!key || key === '/') return false
    const section = key.endsWith('/') ? key.slice(0, -1) : key
    return candidate === section || candidate.startsWith(`${section}/`)
  })
}
