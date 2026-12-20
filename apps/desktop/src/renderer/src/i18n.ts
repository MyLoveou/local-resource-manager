/**
 * 渲染进程唯一的 i18n 实例。
 *
 * - Vue 组件里仍然用 `useI18n()`（必须在 setup 内）；
 * - domain / http / store / router 这类非组件模块用这里导出的 `t`：
 *   `useI18n()` 依赖组件实例，在模块顶层调用会直接抛
 *   "Must be called at the top of a `setup` function"。
 */
import { createI18n } from 'vue-i18n'
import en from '../../locales/en.ts'
import zhCN from '../../locales/zh-CN.ts'

export const DEFAULT_LOCALE = 'zh-CN'

export const i18n = createI18n({
  legacy: false,
  locale: DEFAULT_LOCALE,
  fallbackLocale: DEFAULT_LOCALE,
  messages: {
    en,
    [DEFAULT_LOCALE]: zhCN,
  },
})

/** 非组件模块的翻译入口；与 `app.use(i18n)` 共用同一个实例。 */
export const t = i18n.global.t
