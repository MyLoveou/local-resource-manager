/**
 * 命令面板的纯筛选算法：不依赖 Vue / router / HTTP。
 *
 * 匹配规则：
 * - 大小写不敏感，忽略查询首尾空白；空查询返回全部命令；
 * - title 或 keywords 命中即可：先按原文子串匹配，再按去空白后的子串匹配
 *   （「work dir」能命中「Work Directory」）；
 * - 结果保持输入顺序，不做按相关度重排（稳定）。
 */
export type CommandGroup = 'navigate' | 'action' | 'ai'

export interface CommandItem {
  /** 稳定 id，例如 'nav:home' / 'action:settings' */
  id: string
  /** 已本地化的显示文案（由功能层用 t() 生成） */
  title: string
  group: CommandGroup
  /** 额外匹配词（英文别名、路径、拼音等由功能层给） */
  keywords?: string[]
  disabled?: boolean
}

function normalize(value: string): string {
  return value.trim().toLowerCase()
}

function compact(value: string): string {
  return normalize(value).replace(/\s+/g, '')
}

function matches(text: string, needle: string, compactNeedle: string): boolean {
  const normalized = normalize(text)
  if (normalized.includes(needle)) return true
  if (!compactNeedle) return false
  return compact(text).includes(compactNeedle)
}

export function filterCommands(commands: CommandItem[], query: string): CommandItem[] {
  const needle = normalize(query)
  if (!needle) return commands.slice()
  const compactNeedle = compact(query)
  return commands.filter(
    (command) =>
      matches(command.title, needle, compactNeedle) ||
      (command.keywords?.some((keyword) => matches(keyword, needle, compactNeedle)) ?? false),
  )
}
