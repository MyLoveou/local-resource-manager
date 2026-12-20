#!/usr/bin/env node
/**
 * 统计源码里的 UNVERIFIED 标记（审查 07 F-14）。
 *
 * 标记只说明「这条承诺尚未被实跑验证」，不是待办清单的替代品；每条标记必须写明
 * 未验证的内容与场景。CI（check:desktop）会打印数量与明细；没有标记或标记无说明时失败。
 */
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { dirname, extname, join, relative, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const SCAN_ROOTS = [
  'apps/backend/app',
  'apps/desktop/src',
  'apps/desktop/e2e',
  'apps/desktop/scripts',
]
const EXTENSIONS = new Set(['.py', '.ts', '.vue', '.mjs', '.js'])
const MARKER = /^\s*(?:\/\/|#)\s*UNVERIFIED:\s*(.*)$/
const SKIP_DIRS = new Set(['node_modules', 'out', 'dist', '__pycache__', 'build'])

function walk(dir) {
  const files = []
  for (const entry of readdirSync(dir)) {
    if (SKIP_DIRS.has(entry)) continue
    const path = join(dir, entry)
    if (statSync(path).isDirectory()) files.push(...walk(path))
    else files.push(path)
  }
  return files
}

const rows = []
for (const root of SCAN_ROOTS) {
  for (const file of walk(join(ROOT, root))) {
    if (!EXTENSIONS.has(extname(file))) continue
    const lines = readFileSync(file, 'utf8').split(/\r?\n/)
    lines.forEach((line, index) => {
      const match = MARKER.exec(line)
      if (!match) return
      rows.push({
        file: relative(ROOT, file).replaceAll('\\', '/'),
        line: index + 1,
        text: match[1].trim(),
      })
    })
  }
}

if (rows.length === 0) {
  console.error('[unverified] FAIL: 没有找到任何 UNVERIFIED 标记（F-14 的未验证清单不能是空的）')
  process.exit(1)
}
const empty = rows.filter((row) => !row.text)
if (empty.length > 0) {
  console.error('[unverified] FAIL: 以下标记缺少未验证说明')
  for (const row of empty) console.error(`  ${row.file}:${row.line}`)
  process.exit(1)
}

const byArea = new Map()
for (const row of rows) {
  const area = row.file.startsWith('apps/backend/')
    ? 'backend'
    : row.file.startsWith('apps/desktop/e2e/')
      ? 'desktop-e2e'
      : 'desktop-src'
  byArea.set(area, (byArea.get(area) ?? 0) + 1)
}
console.log(
  `[unverified] ${rows.length} 条标记 / ${new Set(rows.map((row) => row.file)).size} 个文件（` +
    [...byArea.entries()].map(([area, count]) => `${area}=${count}`).join(' ') +
    '）',
)
for (const row of rows) console.log(`  ${row.file}:${row.line} ${row.text}`)
