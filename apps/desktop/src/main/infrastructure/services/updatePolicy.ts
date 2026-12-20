/**
 * 自动更新的来源与签名策略（纯函数、不依赖 Electron，便于单测）。
 *
 * - 默认更新源由 electron-builder 写进 app-update.yml（GitHub Releases）；
 * - UPDATE_FEED_URL 仅作为显式联调/镜像入口：只接受 https（无账号信息），
 *   并且必须同时设置 UPDATE_FEED_URL_ALLOW_CUSTOM=1；
 * - Windows 安装包下载更新后由 electron-updater 默认校验器校验 Authenticode，
 *   publisherName 必须来自 app-update.yml（代码签名证书主体），这里只负责判定它是否可用。
 */

export type UpdateFeedRejection = 'invalid-url' | 'not-https' | 'credentials' | 'not-opted-in'

export interface UpdateFeedPolicy {
  /** 通过校验的自定义 feed 地址；未设置或被拒绝时为 null（安装版继续用内置源） */
  url: string | null
  /** UPDATE_FEED_URL 被设置但未通过校验的原因 */
  rejected: UpdateFeedRejection | null
}

export type UpdateBlockKind = 'feed-rejected' | 'unsupported'

/**
 * 哪些安装形态不启用自动更新（纯判定）。
 *
 * 2026-12-19 起：未签名的安装版不再因缺 publisherName 停用；用户明确要求
 * 在没有代码签名证书的情况下恢复自动更新（electron-updater 此时跳过
 * Authenticode 主体校验，仍校验 latest.yml 的 sha512）。已有 publisherName
 * 的签名包仍由 electron-updater 校验签名主体。自定义 feed 的 https/开关限制
 * 与补丁「绿色版不支持自更新」的判定保持不变。
 */
export function updateBlockKind(
  installed: boolean,
  feed: UpdateFeedPolicy,
): UpdateBlockKind | null {
  if (installed) return null
  if (feed.url) return null
  return feed.rejected ? 'feed-rejected' : 'unsupported'
}

export function resolveUpdateFeed(env: Record<string, string | undefined>): UpdateFeedPolicy {
  const raw = (env.UPDATE_FEED_URL ?? '').trim()
  if (!raw) return { url: null, rejected: null }

  let parsed: URL
  try {
    parsed = new URL(raw)
  } catch {
    return { url: null, rejected: 'invalid-url' }
  }
  if (parsed.protocol !== 'https:') return { url: null, rejected: 'not-https' }
  if (parsed.username || parsed.password) return { url: null, rejected: 'credentials' }
  if (!parsed.hostname) return { url: null, rejected: 'invalid-url' }
  if ((env.UPDATE_FEED_URL_ALLOW_CUSTOM ?? '').trim() !== '1') {
    return { url: null, rejected: 'not-opted-in' }
  }
  // generic provider 用相对路径拼 latest.yml；无尾斜杠会被当成最后一个路径段替换掉。
  if (!parsed.pathname.endsWith('/')) parsed.pathname = `${parsed.pathname}/`
  parsed.hash = ''
  return { url: parsed.toString(), rejected: null }
}

function unquote(value: string): string {
  const text = value.trim()
  if (text.length >= 2) {
    const first = text[0]
    const last = text[text.length - 1]
    if ((first === '"' && last === '"') || (first === "'" && last === "'")) {
      return text.slice(1, -1).replace(/''/g, "'").replace(/\\"/g, '"').trim()
    }
  }
  return text
}

function stripYamlComment(value: string): string {
  // 只处理未加引号的值；引号内的 # 保留。
  if (/^["']/.test(value)) return value
  const index = value.indexOf(' #')
  return (index === -1 ? value : value.slice(0, index)).trim()
}

function cleanNames(names: string[]): string[] {
  return names
    .map((name) => name.trim())
    .filter((name) => name.length > 0 && name !== 'null' && name !== '~')
}

function splitFlowList(body: string): string[] {
  const parts: string[] = []
  let current = ''
  let quote: string | null = null
  for (let index = 0; index < body.length; index++) {
    const char = body[index]
    if (quote) {
      current += char
      if (char === quote) {
        if (quote === "'" && body[index + 1] === "'") {
          current += body[++index]
        } else if (quote === '"' && body[index - 1] === '\\') {
          // 转义引号仍在字符串内
        } else {
          quote = null
        }
      }
    } else if (char === '"' || char === "'") {
      quote = char
      current += char
    } else if (char === ',') {
      parts.push(current)
      current = ''
    } else {
      current += char
    }
  }
  parts.push(current)
  return parts
}

/**
 * 从 app-update.yml 文本里取 publisherName。
 *
 * electron-builder 的 serializeToYaml 会产出标量（`publisherName: CN=...`）
 * 或块列表（`publisherName:\n  - CN=...`）；这里兼容这两种以及 flow 列表/null。
 */
export function publisherNamesFromUpdateConfig(yaml: string): string[] {
  const lines = yaml.split(/\r?\n/)
  for (let index = 0; index < lines.length; index++) {
    const match = /^publisherName\s*:\s*(.*)$/.exec(lines[index])
    if (!match) continue
    const inline = stripYamlComment(match[1].trim())
    if (!inline || inline === 'null' || inline === '~') {
      const names: string[] = []
      for (let next = index + 1; next < lines.length; next++) {
        const line = lines[next]
        if (!/^\s/.test(line)) break
        const item = /^\s*-\s+(.*)$/.exec(line)
        if (!item) break
        names.push(unquote(stripYamlComment(item[1])))
      }
      return cleanNames(names)
    }
    if (inline.startsWith('[')) {
      if (!inline.endsWith(']')) return []
      const body = inline.slice(1, -1).trim()
      if (!body) return []
      return cleanNames(
        splitFlowList(body)
          .map((part) => unquote(stripYamlComment(part)))
          .filter((part) => part !== ''),
      )
    }
    return cleanNames([unquote(inline)])
  }
  return []
}

/** app-update.yml 是否带了可用的签名发布者；没有时 electron-updater 会跳过校验（fail-open） */
export function hasSignedPublisher(yaml: string): boolean {
  return publisherNamesFromUpdateConfig(yaml).length > 0
}
