/**
 * 主进程的翻译入口。
 *
 * Electron 主进程没有 Vue 应用，`useI18n()` 在模块顶层会直接抛错，
 * 所以这里不依赖 vue-i18n：直接读渲染进程同一份 locale 数据，
 * 只做 `{name}` 插值。默认语言与渲染进程一致（zh-CN）。
 */
import en from '../locales/en'
import zhCN from '../locales/zh-CN'

type Dict = Record<string, string>

const messages: Record<string, Dict> = {
  en: en as Dict,
  'zh-CN': zhCN as Dict,
}
const LOCALE = 'zh-CN'

export function t(key: string, params?: Record<string, unknown>): string {
  const text = messages[LOCALE]?.[key] ?? messages['zh-CN']?.[key] ?? key
  if (!params) return text
  return text.replace(/\{(\w+)\}/g, (raw, name: string) =>
    name in params ? String(params[name]) : raw,
  )
}
