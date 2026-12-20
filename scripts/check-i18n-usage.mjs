#!/usr/bin/env node
/**
 * i18n 使用边界检查（门禁）。
 *
 * `vue-i18n` 的 `useI18n()` 只能在组件 `setup()` 里调用；主进程、preload、
 * 以及渲染进程的 domain/application/infrastructure 等模块必须用全局 `t`。
 * 这份清单就是 `apps/desktop/i18n-auto.config.mjs` 里的 exclude。
 *
 * 任何被排除的文件一旦出现 `from 'vue-i18n'` 或 `useI18n(` 就判失败——
 * 这样即使有人再跑一次自动转换，CI 也会拦住。
 */
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { dirname, join, relative, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const HERE = dirname(fileURLToPath(import.meta.url))
const APP = resolve(HERE, '../apps/desktop')
const CONFIG = await import(pathToFileURL(join(APP, 'i18n-auto.config.mjs')).href)

function walk(dir) {
  const out = []
  for (const entry of readdirSync(dir)) {
    const path = join(dir, entry)
    if (statSync(path).isDirectory()) out.push(...walk(path))
    else if (entry.endsWith('.ts') || entry.endsWith('.vue')) out.push(path)
  }
  return out
}

function relOf(abs) {
  return relative(APP, abs).replace(/\\/g, '/')
}

function isExcluded(rel) {
  return CONFIG.exclude.some((pattern) => {
    if (pattern.startsWith('**/')) return rel.endsWith(pattern.slice(3))
    return rel.startsWith(pattern)
  })
}

const offenders = []
for (const file of walk(join(APP, 'src'))) {
  const rel = relOf(file)
  if (!isExcluded(rel)) continue
  const text = readFileSync(file, 'utf8')
  const lines = text.split('\n')
  lines.forEach((line, index) => {
    const trimmed = line.trim()
    // 注释里提到 useI18n 不算违规
    if (trimmed.startsWith('*') || trimmed.startsWith('//') || trimmed.startsWith('/*')) return
    const code = line.replace(/\/\/.*$/, '').replace(/\/\*[\s\S]*?\*\//g, '')
    if (/from\s+['"]vue-i18n['"]/.test(code) || /\buseI18n\s*\(/.test(code)) {
      offenders.push(`${rel}:${index + 1}  ${line.trim()}`)
    }
  })
}

if (offenders.length) {
  console.error('[i18n-usage] FAIL：以下文件在 exclude 清单里，却使用了 useI18n/vue-i18n')
  for (const row of offenders) console.error(`  - ${row}`)
  console.error("  → 渲染进程改用 `import { t } from '@/i18n'`，主进程用 `src/main/i18n.ts`")
  process.exit(1)
}

console.log('[i18n-usage] OK：exclude 清单内没有 useI18n/vue-i18n')
