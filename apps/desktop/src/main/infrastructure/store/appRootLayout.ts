/**
 * 应用根目录（统一根）的纯逻辑：解析指针、目录布局、要复制的界面状态。
 * 不依赖 electron，方便单测。
 */
import { isAbsolute, join } from 'path'

export const ROOT_FILE = 'root.json'

/** 根目录内的固定布局：数据直接在根下，日志与缓存各占一个子目录 */
export interface RootLayout {
  root: string
  data: string
  db: string
  logs: string
  cache: string
}

export function rootLayout(root: string): RootLayout {
  return {
    root,
    data: root,
    db: join(root, 'library.db'),
    logs: join(root, 'logs'),
    cache: join(root, 'cache'),
  }
}

/**
 * 解析 root.json；相对路径、空值、坏 JSON 一律返回 null。
 * 回退到系统目录也比猜一个错误路径安全。
 */
export function parseRootConfig(text: string): string | null {
  try {
    const parsed = JSON.parse(text) as { root?: unknown }
    const value = typeof parsed.root === 'string' ? parsed.root.trim() : ''
    return value && isAbsolute(value) ? value : null
  } catch {
    return null
  }
}

/**
 * 启用统一根目录时顺带复制的界面状态。
 * 主题、最近搜索、浏览会话都在 Local Storage；Preferences 保存窗口/语言等偏好。
 * 复制是 best-effort：文件被 Chromium 占用时允许失败。
 */
export const UI_STATE_ENTRIES = ['Local Storage', 'Session Storage', 'Preferences'] as const
