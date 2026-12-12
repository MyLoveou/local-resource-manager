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
  'empty' | 'missingPlaceholder' | 'tooLong' | 'notAllowed' | 'badArgument'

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

/**
 * 解析渲染进程传来的命令模板，返回可直接 `spawn` 的程序与参数片段。
 *
 * 形状：`<允许的程序> [开关…] {path}`（按空白拆词，与设置页提示一致，
 * 不支持引号包路径——旧实现同样不支持，这里保持用户可见行为不变）。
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

  const tokens = template.split(/\s+/)
  if (tokens.length > MAX_TOKENS || tokens.some((token) => token.length > MAX_TOKEN_LENGTH)) {
    return problem('tooLong')
  }

  const exe = tokens[0]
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

  const argTokens = tokens.slice(1)
  for (const token of argTokens) {
    // {path} 本身由调用方替换成已校验存在的本地文件，放行。
    if (token.includes('{path}')) {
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
