#!/usr/bin/env node
/**
 * 编码守卫：阻止新的乱码进入源码。
 *
 * 历史文件里已有 UTF-8 被按 GBK 解读后再次保存的乱码（如「璧勬簮」「浠撳簱」）。
 * 本脚本按文件记录基线，只拦截「新增或变多」的乱码；修好的文件可以下调基线。
 *
 * 用法：
 *   node scripts/check-encoding.mjs
 *   node scripts/check-encoding.mjs --update-baseline
 */
import { readFileSync, writeFileSync, readdirSync, statSync } from 'node:fs'
import { join, relative, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const baselinePath = join(root, 'scripts', 'encoding-baseline.json')
const scanRoots = ['apps/desktop/src', 'apps/desktop/e2e', 'apps/backend/app', 'apps/backend/tests']
const skipDirs = new Set(['node_modules', '.venv', 'dist', 'out', 'data', '__pycache__', 'test-results'])
const skipExt = new Set([
  '.png', '.jpg', '.jpeg', '.webp', '.gif', '.ico', '.woff', '.woff2', '.ttf',
  '.exe', '.dll', '.zip', '.db', '.asar', '.mp4', '.mkv', '.webm', '.mp3',
  '.wav', '.flac', '.m4a',
])
const markers = [
  '璧勬', '鎵撳紑', '鍒嗗彂', '鏂囦欢', '鎾斁', '鐨勬', '涓嶆', '鏄竴', '浣犲',
  '浠撳簱', '鏌ョ湅', '閫夋嫨', '鍔犺浇', '璁剧疆', '涓婁紶', '鏃犳硶', '鎵ц',
  '鍒犻櫎', '淇濆瓨', '缂栬緫', '鎼滅储', '鍒嗙粍', '鏍囩', '鐢ㄦ埛', '鏂囦',
]
const badChar = '\uFFFD'

function countBad(text) {
  let n = 0
  for (const m of markers) n += text.split(m).length - 1
  n += text.split(badChar).length - 1
  return n
}

function walk(dir, out = []) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (entry.isDirectory()) {
      if (skipDirs.has(entry.name)) continue
      walk(join(dir, entry.name), out)
    } else {
      const p = join(dir, entry.name)
      const ext = entry.name.slice(entry.name.lastIndexOf('.'))
      if (skipExt.has(ext.toLowerCase())) continue
      out.push(p)
    }
  }
  return out
}

const current = {}
for (const rel of scanRoots) {
  const dir = join(root, rel)
  let files
  try {
    files = walk(dir)
  } catch {
    continue
  }
  for (const file of files) {
    let text
    try {
      text = readFileSync(file, 'utf8')
    } catch {
      continue
    }
    const n = countBad(text)
    if (n > 0) current[relative(root, file).replaceAll('\\', '/')] = n
  }
}

if (process.argv.includes('--update-baseline')) {
  const sorted = Object.fromEntries(Object.entries(current).sort(([a], [b]) => a.localeCompare(b)))
  writeFileSync(baselinePath, JSON.stringify(sorted, null, 2) + '\n', 'utf8')
  console.log(`[encoding] 基线已更新：${Object.keys(sorted).length} 个文件`)
  process.exit(0)
}

let baseline = {}
try {
  baseline = JSON.parse(readFileSync(baselinePath, 'utf8'))
} catch {
  console.error(`[encoding] 缺少基线 ${baselinePath}，请先运行 --update-baseline`)
  process.exit(1)
}

const errors = []
for (const [file, n] of Object.entries(current)) {
  const allowed = baseline[file] ?? 0
  if (n > allowed) errors.push(`${file}: ${allowed} -> ${n}`)
}
if (errors.length) {
  console.error('[encoding] FAIL：检测到新增乱码')
  for (const e of errors) console.error('  - ' + e)
  console.error('修复文件，或确认无新增乱码后更新基线。')
  process.exit(1)
}
console.log(`[encoding] OK：${Object.keys(current).length} 个文件有历史乱码，均在基线内`)
