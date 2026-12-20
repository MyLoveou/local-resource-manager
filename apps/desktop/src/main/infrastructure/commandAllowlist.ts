/**
 * `shell:runCommand` 的白名单与参数形态校验。
 *
 * 渲染进程按「设置 → 消费渠道」（`consume_channels`）里的自定义命令模板调起
 * 外部程序，模板由用户自己填，例如 `mpv {path}`。这原本意味着渲染层可以要求
 * 主进程执行**任意 exe + 任意参数**；一旦渲染层出现注入（XSS、被替换的前端
 * 资源），主进程就退化成一台本机命令执行器，而主进程的权限比渲染进程高得多。
 *
 * 这里把授权点收回主进程：只有本文件声明的程序可以被调起，参数也必须是
 * 「开关 + {path}」的形状。未知程序一律拒绝，由调用方记 warning。
 *
 * 注意 spawn 走的是不带 shell 的进程创建，参数里不存在命令拼接；
 * 这里的校验是纵深防御，重点是拦住 cmd / powershell / mshta 一类解释器，
 * 以及播放器的「加载脚本 / 读配置」类开关（见 DANGEROUS_ARG_PREFIXES）。
 */
import { basename, extname, isAbsolute, relative } from 'node:path'
import { tmpdir } from 'node:os'

/**
 * 允许被渲染层调起的程序名（小写、不带 `.exe`）。
 *
 * 只收「打开一个媒体 / 文档文件」这一个用途真实会碰到的程序：
 * 内置示例是 `mpv {path}`（见 locales 与 ConsumeSettingsPanel 的提示文案）。
 * 需要支持新播放器时在这里加一行——这是本机单用户应用里唯一需要人确认的
 * 授权点，不要让渲染层自己决定。
 */
const MEDIA_PLAYERS = [
  'mpv',
  'mpvnet',
  'vlc',
  'potplayer',
  'potplayer64',
  'potplayermini',
  'potplayermini64',
  'kmplayer',
  'kmp64',
  'gomplayer',
  'mpc-hc',
  'mpc-hc64',
  'mpc-be',
  'mpc-be64',
  'wmplayer',
  'ffplay',
]

/** 阅读器 / 图片查看器：漫画、小说、图片走「自定义命令」时常见。 */
const READERS = [
  'sumatrapdf',
  'acrord32',
  'foxitreader',
  'foxitpdfreader',
  'cdisplayex',
  'yacreader',
  'mcomix',
  'comicrack',
  'honeyview',
  'imageglass',
  'nomacs',
  'fsviewer',
]

/** 编辑器 / IDE：把资源丢给外部编辑器是常见诉求（脚本、配置、模型目录）。 */
const EDITORS = [
  'code',
  'code-insiders',
  'cursor',
  'vscodium',
  'notepad',
  'notepad++',
  'sublime_text',
  'idea64',
  'pycharm64',
  'webstorm64',
]

/** 游戏启动器：`game` 类型的「自定义命令」。 */
const LAUNCHERS = ['steam', 'epicgameslauncher', 'goggalaxy', 'battlenet']

export type CommandTemplateProblem =
  | 'empty'
  | 'missingPlaceholder'
  | 'tooLong'
  | 'notAllowed'
  | 'badArgument'
  /** 程序路径含空格却没加引号：`C:\Program Files\mpv\mpv.exe` 被空白拆成了两段。 */
  | 'pathHasSpaces'
  /** 引号没有闭合：`"C:\Program Files\mpv\mpv.exe --play`。 */
  | 'quoteUnclosed'

const ALLOWED_COMMANDS: ReadonlySet<string> = new Set([
  ...MEDIA_PLAYERS,
  ...READERS,
  ...EDITORS,
  ...LAUNCHERS,
])

/**
 * 各程序里能「再执行一段代码 / 再加载一份配置」的开关，一律拒绝。
 *
 * 这是尽力而为的名单：真正兜底的是上面的程序白名单——不在表里的程序根本
 * 起不来。名单里的程序各有脚本机制，逐个穷举不现实，所以这里保持短小、
 * 只覆盖已知的默认脚本入口，新增程序时顺手补一条。
 */
const DANGEROUS_ARG_PREFIXES = [
  '--script',
  '--scripts',
  '--input-conf',
  '--config',
  '--include',
  '--load-scripts',
  '--input-ipc-server',
  '--extraintf',
  '--sout',
]

const MAX_TEMPLATE_LENGTH = 2048
const MAX_TOKENS = 16
const MAX_TOKEN_LENGTH = 512

/** 开关形状：`-x`、`--foo`、`--foo=bar`；值里只允许常见字符，不含引号与空白。 */
const ARG_TOKEN = /^--?[A-Za-z0-9][\w.-]*(?:=[\w.:+/\\-]*)?$/
/** 占位符只能独占一段，或作为 `--flag={path}` 的右值；`{path}x` 这类拼接会改坏路径。 */
const PLACEHOLDER_TOKEN = /^(?:--?[\w.-]+=)?\{path\}$/

export type CommandTemplate = {
  /** 程序名或绝对路径，交给 `spawn` 直接执行（不经 shell）。 */
  exe: string
  /** 除程序名外的参数原样片段，`{path}` 由调用方替换成具体文件路径。 */
  argTokens: string[]
}

export type ParsedCommand =
  { ok: true; command: CommandTemplate } | { ok: false; problem: CommandTemplateProblem }

function problem(reason: CommandTemplateProblem): ParsedCommand {
  return { ok: false, problem: reason }
}

function normalizeName(token: string): string {
  return basename(token)
    .toLowerCase()
    .replace(/\.exe$/, '')
}

function isDangerousArg(token: string): boolean {
  const flag = token.split('=')[0].toLowerCase()
  return DANGEROUS_ARG_PREFIXES.some((prefix) => flag === prefix || flag.startsWith(`${prefix}-`))
}

/**
 * 临时目录是下载 / 解压的默认落地位置：允许从这里起程序，等于允许跑刚下载的 payload。
 * 便携安装（`D:\Tools\mpv\mpv.exe`）仍然放行——这里只挡「每个用户都能写」的临时区。
 */
function isScratchPath(exe: string): boolean {
  const scratch = [tmpdir(), process.env.TEMP, process.env.TMP].filter(
    (dir): dir is string => typeof dir === 'string' && dir !== '',
  )
  return scratch.some((dir) => {
    const rel = relative(dir, exe)
    return rel !== '' && !rel.startsWith('..') && !isAbsolute(rel)
  })
}

/** `..\x.exe` 这类带父目录段的相对片段不参与白名单判定。 */
function hasParentSegment(exe: string): boolean {
  return exe.split(/[\\/]/).includes('..')
}

type SplitCommand = { exe: string; argSource: string } | { error: CommandTemplateProblem }

/**
 * 把模板拆成「程序段」和「参数段」，程序段允许用英文引号包住含空格的路径。
 *
 * 例如 `"C:\Program Files\mpv\mpv.exe" --play {path}`：
 * 程序段是整条带空格的路径，参数段是 `--play {path}`。引号只用于**程序段**，
 * 参数里出现引号仍然按非法参数处理（避免把引号语义带进 spawn 参数）。
 *
 * 不带引号、又以 `X:\` / `\\` 开头且完全没有扩展名的第一段，几乎必然是
 * 「路径里有空格被拆开了」——单独给出 `pathHasSpaces`，不要再落到
 * `notAllowed`（那会让用户以为程序不在白名单，实际只是少了引号）。
 * 有扩展名但不是 `.exe`（`mpv.bat`）仍按 `notAllowed` 处理，避免把
 * 「程序类型不对」误报成「少了引号」。
 */
function splitCommand(template: string): SplitCommand {
  const quote = template[0]
  if (quote === '"' || quote === "'") {
    const close = template.indexOf(quote, 1)
    if (close < 0) return { error: 'quoteUnclosed' }
    const exe = template.slice(1, close).trim()
    if (!exe) return { error: 'empty' }
    const rest = template.slice(close + 1)
    // 引号后必须跟空白或直接结束：`"mpv"x` 这种粘连是畸形模板，不是合法参数。
    if (rest !== '' && !/^\s/.test(rest)) return { error: 'badArgument' }
    return { exe, argSource: rest.trim() }
  }
  const match = /^(\S+)(?:\s+([\s\S]*))?$/.exec(template)
  if (!match?.[1]) return { error: 'empty' }
  const exe = match[1]
  // 带盘符/UNC 却连扩展名都没有，基本只剩一种解释：路径里的空格把程序段截断了。
  // 有扩展名但不是 .exe（`mpv.bat`）仍走 notAllowed，别把「类型不对」说成「少了引号」。
  if (/^[A-Za-z]:[\\/]|^\\\\/.test(exe) && !extname(exe)) {
    return { error: 'pathHasSpaces' }
  }
  return { exe, argSource: (match[2] ?? '').trim() }
}

type SplitArgs = { tokens: string[] } | { error: CommandTemplateProblem }

/**
 * 把参数段拆成 argv 片段，并剥掉「整段被一对英文双引号包住」的外层引号。
 *
 * 为什么要剥：`mpv --play "{path}"` 这种写法在 `{path}` 换成真实路径后，argv 里会
 * 留下字面引号（`"C:\media\a b.mkv"`），播放器打不开文件。引号只用于让模板
 * 表达「这一段是一个整体」，不进 argv。剥离后含空格的一段仍是单个 argv 元素。
 *
 * 不支持半包引号（`--x="a b"`、`"a"b`）：会落到 `badArgument`，避免猜用户意图。
 */
function splitArgs(source: string): SplitArgs {
  const tokens: string[] = []
  let i = 0
  while (i < source.length) {
    if (/\s/.test(source[i])) {
      i += 1
      continue
    }
    if (source[i] === '"') {
      const close = source.indexOf('"', i + 1)
      if (close < 0) return { error: 'quoteUnclosed' }
      const token = source.slice(i + 1, close)
      const next = source[close + 1]
      if (!token || (next !== undefined && !/\s/.test(next))) return { error: 'badArgument' }
      tokens.push(token)
      i = close + 1
      continue
    }
    let end = i
    while (end < source.length && !/\s/.test(source[end])) end += 1
    const token = source.slice(i, end)
    if (token.includes('"')) return { error: 'badArgument' }
    tokens.push(token)
    i = end
  }
  return { tokens }
}

/**
 * 解析渲染进程传来的命令模板，返回可直接 `spawn` 的程序与参数片段。
 *
 * 形状：`<允许的程序> [开关…] {path}`。程序是含空格路径时用英文引号包住：
 * `"C:\Program Files\mpv\mpv.exe" --play {path}`。引号只包程序段；
 * 参数按空白拆词，`{path}` 单独成段。
 *
 * @param raw 渲染进程传来的 `payload.template`
 * @returns `ok: true` 时可直接执行；`ok: false` 时由调用方按 `problem` 决定文案
 */
export function parseCommandTemplate(raw: unknown): ParsedCommand {
  if (typeof raw !== 'string') return problem('empty')
  const template = raw.trim()
  if (!template) return problem('empty')
  if (template.length > MAX_TEMPLATE_LENGTH) return problem('tooLong')
  if (!template.includes('{path}')) return problem('missingPlaceholder')

  const split = splitCommand(template)
  if ('error' in split) return problem(split.error)

  const exe = split.exe
  const args = splitArgs(split.argSource)
  if ('error' in args) return problem(args.error)
  const argTokens = args.tokens
  if (
    argTokens.length + 1 > MAX_TOKENS ||
    exe.length > MAX_TOKEN_LENGTH ||
    argTokens.some((token) => token.length > MAX_TOKEN_LENGTH)
  ) {
    return problem('tooLong')
  }

  if (!exe) return problem('empty')
  if (/["'`]/.test(exe)) return problem('notAllowed')

  // 带目录的写法必须是绝对路径 + .exe；相对路径能借工作目录指向任何地方。
  const hasSeparator = exe.includes('\\') || exe.includes('/')
  if (hasSeparator) {
    if (!isAbsolute(exe)) return problem('notAllowed')
    if (extname(exe).toLowerCase() !== '.exe') return problem('notAllowed')
    // UNC 共享、`..` 片段、临时目录：都是「别人能放文件进去」的位置。
    if (/^[\\/]{2}/.test(exe) || hasParentSegment(exe) || isScratchPath(exe)) {
      return problem('notAllowed')
    }
  }
  if (!ALLOWED_COMMANDS.has(normalizeName(exe))) return problem('notAllowed')

  for (const token of argTokens) {
    // {path} 由调用方替换成已校验存在的本地文件；只允许整段或 `--flag={path}` 形态，
    // 防止 `{path}x` 把扩展名/后缀拼到真实路径上。
    if (token.includes('{path}')) {
      if (!PLACEHOLDER_TOKEN.test(token)) return problem('badArgument')
      if (isDangerousArg(token)) return problem('badArgument')
      continue
    }
    if (!ARG_TOKEN.test(token)) return problem('badArgument')
    if (isDangerousArg(token)) return problem('badArgument')
  }
  return { ok: true, command: { exe, argTokens } }
}

/** 白名单内容（只读），供测试与排查用。 */
export function allowedCommands(): string[] {
  return [...ALLOWED_COMMANDS]
}
