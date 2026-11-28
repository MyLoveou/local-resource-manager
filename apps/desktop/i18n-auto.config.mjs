/**
 * i18n 自动转换的白名单/黑名单。
 *
 * 只有 Vue 组件可以用 `useI18n()`。主进程、preload、以及渲染进程里的
 * domain/application/infrastructure 等非组件模块必须用全局 `t`
 * （渲染进程 `@/i18n`，主进程 `src/main/i18n.ts`），否则模块加载即抛错。
 *
 * 由 `scripts/i18n-auto.mjs` 读取：只把这些 include 的 .vue 送进转换器。
 */
export const include = ['src/renderer/src/**/*.vue']

export const exclude = [
  'src/main/',
  'src/preload/',
  'src/renderer/src/domain/',
  'src/renderer/src/application/',
  'src/renderer/src/infrastructure/',
  'src/renderer/src/router/',
  'src/renderer/src/hooks/',
  'src/renderer/src/utils/',
  'src/renderer/src/static/',
  'src/locales/',
  '**/*.test.ts',
]

export const i18nPath = 'src/locales/zh-CN.ts'
export const langPath = ['src/locales/en.ts']
