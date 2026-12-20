import { readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { dirname, join, relative, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const BASELINE = join(ROOT, 'scripts', 'design-tokens-baseline.json')
const UPDATE = process.argv.includes('--update-baseline')
const SRC = join(ROOT, 'apps/desktop/src/renderer/src')
const SKIP = new Set(['ui/styles', 'ui/themes'])
const HEX = /#[0-9a-fA-F]{3,8}\b/g
const PX_FONT = /font-size\s*:\s*\d+(?:\.\d+)?px/g

function walk(dir, out = []) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (entry.name.startsWith('.')) continue
    const full = join(dir, entry.name)
    const rel = relative(SRC, full).replaceAll('\\', '/')
    if (entry.isDirectory()) {
      if (entry.name === 'node_modules' || SKIP.has(rel)) continue
      walk(full, out)
    } else if (/\.(vue|css|less)$/.test(entry.name)) {
      out.push({ full, rel })
    }
  }
  return out
}

function styleText(file) {
  const text = readFileSync(file.full, 'utf8')
  if (!file.full.endsWith('.vue')) return text
  const blocks = [...text.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/gi)].map((m) => m[1])
  const inline = [...text.matchAll(/\bstyle="([^"]*)"/gi)].map((m) => m[1])
  return [...blocks, ...inline].join('\n')
}

const counts = {}
for (const file of walk(SRC)) {
  const text = styleText(file)
  const hex = text.match(HEX)?.length ?? 0
  const px = text.match(PX_FONT)?.length ?? 0
  if (hex || px) counts[file.rel] = { hex, px }
}

if (UPDATE) {
  writeFileSync(BASELINE, `${JSON.stringify(counts, null, 2)}\n`, 'utf8')
  console.log(`[design-tokens] baseline updated: ${Object.keys(counts).length} files`)
  process.exit(0)
}

let baseline = {}
try {
  baseline = JSON.parse(readFileSync(BASELINE, 'utf8'))
} catch {
  baseline = {}
}

const errors = []
for (const [file, now] of Object.entries(counts)) {
  const allowed = baseline[file] ?? { hex: 0, px: 0 }
  if (now.hex > allowed.hex) {
    errors.push(`${file}: 新增 ${now.hex - allowed.hex} 处裸 hex（现 ${now.hex}）`)
  }
  if (now.px > allowed.px) {
    errors.push(`${file}: 新增 ${now.px - allowed.px} 处 px 字号（现 ${now.px}）`)
  }
}

if (errors.length) {
  console.error('[design-tokens] FAIL')
  for (const error of errors) console.error(`  - ${error}`)
  console.error('请用 --sm-color-*/--sm-font-* 令牌；确需新增请说明并更新基线。')
  process.exit(1)
}

console.log(`[design-tokens] OK: ${Object.keys(counts).length} 个文件含裸样式，未超过基线`)
