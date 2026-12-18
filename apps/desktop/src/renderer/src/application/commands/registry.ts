/**
 * 命令面板用例层：构建命令表并把 command id 调度到注入的既有动作。
 *
 * - 不 import Vue / router 实例：导航、弹窗、主题等副作用全部由组合根注入；
 * - 标题走全局 t()；资源类型标题复用 TYPE_PROFILES（已有的本地化标签）；
 * - AI 入口复用顶栏 AI 下拉的打开项（标题/可用性同一来源），只做「打开入口」，
 *   不提供提问或生成类命令。
 */
import { t } from '@/i18n'
import { TYPE_PROFILES } from '@/domain/libraryTypes'
import type { CommandItem } from '@/domain/commands/filter'

export type CommandTheme = 'default' | 'dark'

/** 现有顶栏 AI 下拉的入口键。 */
export type AiEntryKey =
  'ai-assistant' | 'ai-center' | 'ai-search' | 'ai-models' | 'ai-jobs' | 'ai-suggestions'

export interface AiEntryOption {
  key: string
  label: string
}

export interface CommandDeps {
  /** 路由导航（可带 query 的路径，如 '/ai?tab=models'）。 */
  navigate: (path: string) => void
  openImport: () => void
  openWorkDirectory: () => void
  openSettings: () => void
  setTheme: (theme: CommandTheme) => void
  openAi: (entry: AiEntryKey) => void
  /** 顶栏 AI 下拉当前的打开项（已本地化、已按可用性过滤）。 */
  aiEntries: readonly AiEntryOption[]
}

/** 资源类型的英文别名/路径，便于英文或类型名查询命中。 */
const TYPE_KEYWORDS: Record<string, string[]> = {
  image: ['image', 'images', 'photo', 'photos'],
  video: ['video', 'videos'],
  movie: ['movie', 'movies', 'film'],
  anime: ['anime', 'series'],
  av: ['av'],
  audio: ['audio', 'music'],
  novel: ['novel', 'novels', 'book'],
  game: ['game', 'games'],
  model: ['model', 'models', '3d'],
  comic: ['comic', 'manga'],
  work_directory: ['work directory', 'working directory', 'workspace'],
}

/** AI 入口键 → 命令 id（与现有 aiOptions 的 key 对齐）。 */
const AI_COMMAND_IDS: Record<string, string> = {
  'ai-assistant': 'ai:assistant',
  'ai-center': 'ai:center',
  'ai-search': 'ai:search',
  'ai-models': 'ai:models',
  'ai-jobs': 'ai:jobs',
  'ai-suggestions': 'ai:suggestions',
}

/** 命令 id → AI 入口键（runCommand 调度用）。 */
const AI_ENTRY_BY_COMMAND_ID: Record<string, AiEntryKey> = {
  'ai:assistant': 'ai-assistant',
  'ai:center': 'ai-center',
  'ai:search': 'ai-search',
  'ai:models': 'ai-models',
  'ai:jobs': 'ai-jobs',
  'ai:suggestions': 'ai-suggestions',
}

/**
 * 构建命令表：顺序即默认展示顺序（导航 → 操作 → AI），筛选算法保持该顺序。
 * 命令 id 稳定，供 runCommand 调度与测试定位。
 */
export function buildCommands(deps: CommandDeps): CommandItem[] {
  const items: CommandItem[] = [
    {
      id: 'nav:home',
      title: t('home' /* i18n: 首页 */),
      group: 'navigate',
      keywords: ['home', 'start', '首页'],
    },
    ...TYPE_PROFILES.map<CommandItem>((profile) => ({
      id: `nav:${profile.type}`,
      title: profile.label,
      group: 'navigate',
      keywords: [profile.type, profile.routePath, ...(TYPE_KEYWORDS[profile.type] ?? [])],
    })),
    {
      id: 'action:import',
      title: t('import' /* i18n: 导入 */),
      group: 'action',
      keywords: ['import', '导入'],
    },
    {
      id: 'action:work-directory',
      title: t('addWorkDirectory' /* i18n: 添加工作目录 */),
      group: 'action',
      keywords: ['add work directory', 'working directory', 'folder', '工作目录'],
    },
    {
      id: 'action:settings',
      title: t('settings' /* i18n: 设置 */),
      group: 'action',
      keywords: ['settings', 'preferences', '设置'],
    },
    {
      id: 'theme:default',
      title: t('commandThemeDefault' /* i18n: 切换到默认主题 */),
      group: 'action',
      keywords: ['theme', 'default', 'light', '主题', '默认', '亮色'],
    },
    {
      id: 'theme:dark',
      title: t('commandThemeDark' /* i18n: 切换到暗色主题 */),
      group: 'action',
      keywords: ['theme', 'dark', '主题', '暗色', '深色'],
    },
  ]
  for (const entry of deps.aiEntries) {
    const id = AI_COMMAND_IDS[entry.key]
    if (!id) continue
    items.push({
      id,
      title: entry.label,
      group: 'ai',
      keywords: ['ai', entry.key, entry.label],
    })
  }
  return items
}

/**
 * 执行命令：只做 id → 注入动作的调度，不碰 DOM；命令不存在时返回 false 且不报错。
 * disabled 项由命令面板拦截，不会走到这里。
 */
export function runCommand(id: string, deps: CommandDeps): boolean {
  switch (id) {
    case 'nav:home':
      deps.navigate('/')
      return true
    case 'action:import':
      deps.openImport()
      return true
    case 'action:work-directory':
      deps.openWorkDirectory()
      return true
    case 'action:settings':
      deps.openSettings()
      return true
    case 'theme:default':
      deps.setTheme('default')
      return true
    case 'theme:dark':
      deps.setTheme('dark')
      return true
  }
  const aiEntry = AI_ENTRY_BY_COMMAND_ID[id]
  if (aiEntry) {
    deps.openAi(aiEntry)
    return true
  }
  if (id.startsWith('nav:')) {
    const profile = TYPE_PROFILES.find((item) => `nav:${item.type}` === id)
    if (profile) {
      deps.navigate(`/library/${profile.type}`)
      return true
    }
  }
  return false
}
