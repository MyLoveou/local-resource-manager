/**
 * 设置弹窗的导航规则：合法 tab、记忆上次位置、按关键字过滤分组与搜索后的回退。
 *
 * 与 Vue 组件解耦，便于单测；section 的文案与懒加载组件在 settingsSections.ts 里组装。
 */
export type SettingsTab =
  | 'scrape'
  | 'assistant'
  | 'interface'
  | 'system'
  | 'consume'
  | 'watch'
  | 'parse'
  | 'network'
  | 'update'

export type SettingsGroupId = 'library' | 'playback' | 'assistant' | 'app'

export interface SettingsNavItem {
  id: SettingsTab
  label: string
  desc: string
  keywords: string
}

export interface SettingsNavGroup<T extends SettingsNavItem = SettingsNavItem> {
  id: SettingsGroupId
  label: string
  items: T[]
}

const SETTINGS_TABS: readonly SettingsTab[] = [
  'scrape',
  'assistant',
  'interface',
  'system',
  'consume',
  'watch',
  'parse',
  'network',
  'update',
]

export function isSettingsTab(value: string | null | undefined): value is SettingsTab {
  return (SETTINGS_TABS as readonly (string | null | undefined)[]).includes(value)
}

export function restoreSettingsTab(stored: string | null | undefined): SettingsTab {
  return isSettingsTab(stored) ? stored : 'scrape'
}

/**
 * 按「名称 + 描述 + 关键字」过滤导航分组，空关键字原样返回。
 * 只返回仍有命中项的分组，顺序保持不变。
 */
export function filterSettingsGroups<T extends SettingsNavItem>(
  groups: readonly SettingsNavGroup<T>[],
  keyword: string,
): SettingsNavGroup<T>[] {
  const needle = keyword.trim().toLowerCase()
  if (!needle) return [...groups]
  return groups
    .map((group) => ({
      ...group,
      items: group.items.filter((item) =>
        `${item.label} ${item.desc} ${item.keywords}`.toLowerCase().includes(needle),
      ),
    }))
    .filter((group) => group.items.length > 0)
}

/** 搜索把当前 tab 过滤掉之后，应切换到第一个仍可见的 tab；不需要切换时返回 null。 */
export function fallbackSettingsTab(
  groups: readonly SettingsNavGroup[],
  activeTab: SettingsTab,
): SettingsTab | null {
  if (!groups.length) return null
  const visible = groups.some((group) => group.items.some((item) => item.id === activeTab))
  return visible ? null : (groups[0].items[0]?.id ?? null)
}
