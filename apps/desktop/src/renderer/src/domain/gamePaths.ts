/**
 * 游戏配置面板的路径规则：纯函数，无 Vue / HTTP / 文件系统依赖。
 *
 * 后端仍是最终校验方：`GameConfigIn.savePaths` 的绝对路径、去重与 ≤10 规则不变。
 * 这里只负责前端草稿列表的合并与检测建议的差集，方便单测。
 */

/** 与后端 `game_saves.py::_MAX_PATHS` 一致。 */
export const MAX_SAVE_PATHS = 10

/**
 * 与后端 `type_profile.GAME_LAUNCH_EXTENSIONS` 一致（见 gamePaths.test.ts 的对照测试）。
 * 不带点号，供 Electron `selectFiles` 的 filters 直接使用。
 */
export const LAUNCH_FILE_EXTENSIONS = ['exe', 'bat', 'cmd', 'lnk'] as const

export type GameSavePathSuggestion = {
  path: string
  exists: boolean
  label: string
}

export type MergeSavePathsResult = {
  list: string[]
  /** 本次从 `added` 追加进列表的条数。 */
  added: number
  /** `added` 中未追加的条数（重复、空白或超出上限）。 */
  skipped: number
  /** `added` 中因重复或空白未追加的条数。 */
  duplicates: number
  /** `added` 中因列表已满未追加的条数。 */
  overflow: number
}

/**
 * 合并存档目录：去重、保持既有顺序、新目录按传入顺序追加。
 * 已存在项原样保留（不改历史数据）；新项先 trim，精确字符串比较（大小写与斜杠不归一化）；
 * 结果不超过 `max`。
 */
export function mergeSavePaths(
  existing: readonly string[],
  added: readonly string[],
  max: number = MAX_SAVE_PATHS,
): MergeSavePathsResult {
  const limit = Number.isFinite(max) ? Math.max(0, Math.floor(max)) : 0
  const list: string[] = []
  const seen = new Set<string>()
  const existingSet = new Set(existing)
  for (const value of existing) {
    if (!value || seen.has(value)) continue
    if (list.length >= limit) break
    seen.add(value)
    list.push(value)
  }
  let addedCount = 0
  let duplicates = 0
  let overflow = 0
  for (const raw of added) {
    const value = raw.trim()
    if (!value || existingSet.has(value) || seen.has(value)) {
      duplicates += 1
      continue
    }
    if (list.length >= limit) {
      overflow += 1
      continue
    }
    seen.add(value)
    list.push(value)
    addedCount += 1
  }
  return { list, added: addedCount, skipped: duplicates + overflow, duplicates, overflow }
}

/**
 * 检测建议里尚未加入列表的存档目录（保持原顺序与原始对象，按路径去重，空白项忽略）。
 */
export function missingSaveSuggestions<T extends { path: string }>(
  existing: readonly string[],
  suggestions: readonly T[],
): T[] {
  const seen = new Set(existing)
  const missing: T[] = []
  for (const suggestion of suggestions) {
    const path = suggestion.path.trim()
    if (!path || seen.has(path)) continue
    seen.add(path)
    missing.push(suggestion)
  }
  return missing
}

/** 手动输入：按行切分、trim、去空；不去重（去重交给 mergeSavePaths）。 */
export function parseManualPaths(text: string): string[] {
  return text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
}

/** 启动项候选缺少 label 时的兜底：取路径最后一段，不做文件系统访问。 */
export function fileNameFromPath(path: string): string {
  const trimmed = path.trim().replace(/[\\/]+$/, '')
  if (!trimmed) return ''
  const parts = trimmed.split(/[\\/]/)
  return parts[parts.length - 1] ?? ''
}
