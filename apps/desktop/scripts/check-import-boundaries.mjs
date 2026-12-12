/**
 * 分层边界门禁。三条规则（RULES）：
 * 1. views/、components/、ui/ 不得新增对 infrastructure 与 application/stores 的依赖
 *    （UI 层只应依赖 hooks / application 用例 / domain）；
 * 2. domain/ 不得依赖 infrastructure（IO）与 application（Vue 状态）；
 * 3. infrastructure/ 不得依赖 application（含 stores 与 notify）。
 * hooks/ 是刻意保留的 infrastructure 收口层（HTTP 都从这里进），不在规则内。
 *
 * 存量违规记录在 scripts/import-boundaries-baseline.json（文件 -> 命中模块），
 * 默认检查只报告「不在基线中」的新增违规；基线内条目允许，但会输出计数。
 * 基线只减不增，且只允许 UI 层进基线；domain / infrastructure 的命中必须清零，
 * --update-baseline 遇到它们会直接失败，避免反向依赖被合法化。
 * 确需更新 UI 基线时用 --update-baseline 并在评审中说明理由。
 *
 * 用法：
 *   node scripts/check-import-boundaries.mjs                   检查（非 0 退出 = 新增违规）
 *   node scripts/check-import-boundaries.mjs --update-baseline 重写基线
 */
import { readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { spawnSync } from 'node:child_process'
import { dirname, join, relative, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import ts from 'typescript'
import { parse } from 'vue/compiler-sfc'

const DESKTOP = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const REPO = resolve(DESKTOP, '..', '..')
const RENDERER = join(DESKTOP, 'src', 'renderer', 'src')
const BASELINE = join(DESKTOP, 'scripts', 'import-boundaries-baseline.json')
const UPDATE = process.argv.includes('--update-baseline')
const baseRevision = process.env.IMPORT_BOUNDARY_BASE_SHA
const EXTENSIONS = new Set(['.vue', '.ts', '.tsx', '.js', '.jsx', '.mjs', '.cjs'])

/**
 * 分层规则（层 -> 禁止依赖的目录）：
 * - ui（views/components/ui）只依赖 hooks / application 用例 / domain；
 * - domain 是纯规则层，不得依赖 IO（infrastructure）或 Vue 应用状态（application）；
 * - infrastructure 是适配层，不得反向依赖 application（含 stores 与 notify）。
 * hooks 是刻意保留的 infrastructure 收口层（HTTP 都从这里进），不在此列。
 * 只有 ui 层允许存量进基线；domain / infrastructure 的命中必须当场清零，
 * 防止 `--update-baseline` 把新的反向依赖合法化。
 */
const RULES = [
  {
    layer: 'ui',
    dirs: ['views', 'components', 'ui'].map((name) => join(RENDERER, name)),
    forbidden: ['infrastructure', 'application/stores'],
    allowBaseline: true,
  },
  {
    layer: 'domain',
    dirs: [join(RENDERER, 'domain')],
    forbidden: ['infrastructure', 'application'],
    allowBaseline: false,
  },
  {
    layer: 'infrastructure',
    dirs: [join(RENDERER, 'infrastructure')],
    forbidden: ['application'],
    allowBaseline: false,
  },
]

function resolveSpecifier(file, spec) {
  if (spec.startsWith('@/')) return resolve(RENDERER, spec.slice(2))
  if (spec.startsWith('@infrastructure/') || spec.startsWith('@application/')) {
    return resolve(RENDERER, spec.slice(1))
  }
  if (spec.startsWith('./') || spec.startsWith('../')) return resolve(dirname(file), spec)
  return undefined
}

function walk(dir, out = []) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (entry.name.startsWith('.')) continue
    if (entry.isDirectory()) {
      if (entry.name === 'node_modules') continue
      walk(join(dir, entry.name), out)
    } else if (EXTENSIONS.has(entry.name.slice(entry.name.lastIndexOf('.')))) {
      out.push(join(dir, entry.name))
    }
  }
  return out
}

function forbiddenSpecifiers(file, text, forbidden) {
  const hits = new Set()
  function visit(node) {
    let specifier
    if (ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) {
      specifier = node.moduleSpecifier
    } else if (ts.isCallExpression(node) && node.expression.kind === ts.SyntaxKind.ImportKeyword) {
      specifier = node.arguments[0]
    } else if (ts.isImportTypeNode(node) && ts.isLiteralTypeNode(node.argument)) {
      specifier = node.argument.literal
    } else if (ts.isExternalModuleReference(node)) {
      specifier = node.expression
    }
    if (specifier && ts.isStringLiteralLike(specifier)) {
      const resolved = resolveSpecifier(file, specifier.text)
      if (resolved) {
        const path = relative(RENDERER, resolved).replaceAll('\\', '/')
        if (forbidden.some((layer) => path === layer || path.startsWith(`${layer}/`))) {
          hits.add(`@/${path}`)
        }
      }
    }
    ts.forEachChild(node, visit)
  }
  if (file.endsWith('.vue')) {
    const { descriptor, errors } = parse(text, { filename: file })
    if (errors.length) throw new Error(`${file}: ${errors.map(String).join('\n')}`)
    for (const block of [descriptor.script, descriptor.scriptSetup]) {
      if (block)
        visit(
          ts.createSourceFile(
            `component.${block.lang ?? 'js'}`,
            block.content,
            ts.ScriptTarget.Latest,
          ),
        )
    }
  } else {
    visit(ts.createSourceFile(file, text, ts.ScriptTarget.Latest))
  }
  return [...hits].sort()
}

function scan() {
  const violations = new Map()
  for (const rule of RULES) {
    for (const dir of rule.dirs) {
      for (const file of walk(dir)) {
        const hits = forbiddenSpecifiers(file, readFileSync(file, 'utf8'), rule.forbidden)
        if (hits.length === 0) continue
        const rel = relative(REPO, file).replaceAll('\\', '/')
        const previous = violations.get(rel)
        violations.set(rel, {
          layer: rule.layer,
          allowBaseline: rule.allowBaseline,
          hits: new Set([...(previous?.hits ?? []), ...hits]),
        })
      }
    }
  }
  return violations
}

function readBaseline() {
  try {
    return JSON.parse(readFileSync(BASELINE, 'utf8'))
  } catch {
    return {}
  }
}

function sortedObject(map) {
  const out = {}
  for (const key of [...map.keys()].sort()) out[key] = [...map.get(key)].sort()
  return out
}

function countHits(map) {
  let total = 0
  for (const value of map.values()) {
    total += value instanceof Set ? value.size : value.hits.size
  }
  return total
}

const LAYER_LABELS = {
  ui: 'UI 层（views/components/ui）',
  domain: 'domain 层',
  infrastructure: 'infrastructure 层',
}

const current = scan()
const baselineCandidates = new Map(
  [...current]
    .filter(([, entry]) => entry.allowBaseline)
    .map(([file, entry]) => [file, entry.hits]),
)
const hard = [...current].filter(([, entry]) => !entry.allowBaseline)

if (UPDATE) {
  if (hard.length > 0) {
    console.error(
      '[import-boundaries] FAIL：domain / infrastructure 层的违规不能写入基线，请先清零：',
    )
    for (const [file, entry] of hard) {
      for (const spec of entry.hits) console.error(`  - [${entry.layer}] ${file} -> ${spec}`)
    }
    process.exit(1)
  }
  const previous = readBaseline()
  const next = sortedObject(baselineCandidates)
  writeFileSync(BASELINE, `${JSON.stringify(next, null, 2)}\n`, 'utf8')
  const before = Object.keys(previous).length
  const after = Object.keys(next).length
  console.log(
    `[import-boundaries] 基线已重写：${after} 个文件 / ${countHits(baselineCandidates)} 条命中（原 ${before} 个文件）`,
  )
  if (before > 0 && after > before) {
    console.warn(
      '[import-boundaries] 注意：基线文件数增加。基线只减不增，新增条目须在评审中说明理由。',
    )
  }
  process.exit(0)
}

const baseline = readBaseline()
if (baseRevision) {
  if (!/^[0-9a-f]{40}$/i.test(baseRevision)) throw new Error('预期使用 PR 的基准提交 SHA')
  const path = relative(REPO, BASELINE).replaceAll('\\', '/')
  const previous = spawnSync('git', ['cat-file', 'blob', `${baseRevision}:${path}`], {
    cwd: REPO,
    encoding: 'utf8',
  })
  if (previous.error) throw previous.error
  if (previous.status === 0) {
    const original = JSON.parse(previous.stdout)
    for (const [file, modules] of Object.entries(baseline)) {
      const added = modules.filter((module) => !original[file]?.includes(module))
      if (added.length) throw new Error(`PR 增加了分层例外 ${file}: ${added.join('、')}`)
    }
  } else {
    const base = spawnSync('git', ['cat-file', '-e', `${baseRevision}^{commit}`], { cwd: REPO })
    if (base.status !== 0) throw new Error('无法读取 PR 的基准提交')
    console.log('[import-boundaries] 基准提交尚未建立分层例外清单')
  }
}
const added = []
for (const [file, entry] of current) {
  // 只有 UI 层允许用基线豁免；domain / infrastructure 的命中一律算新增。
  const allowed = entry.allowBaseline ? new Set(baseline[file] ?? []) : new Set()
  for (const spec of entry.hits) {
    if (!allowed.has(spec)) added.push({ file, spec, layer: entry.layer })
  }
}

const addedFiles = [...new Set(added.map((item) => item.file))].sort()
const stale = []
for (const [file, modules] of Object.entries(baseline)) {
  const now = current.get(file)?.hits
  for (const spec of modules) {
    if (!now?.has(spec)) stale.push({ file, spec })
  }
}

const baselineFiles = Object.keys(baseline).length
const baselineEntries = Object.values(baseline).reduce((sum, modules) => sum + modules.length, 0)

if (added.length > 0) {
  console.error('[import-boundaries] FAIL：检测到新增跨层依赖')
  for (const file of addedFiles) {
    console.error(`  - ${file}`)
    for (const item of added.filter((entry) => entry.file === file)) {
      console.error(`      + [${LAYER_LABELS[item.layer]}] ${item.spec}`)
    }
  }
  console.error(
    'ui 不得依赖 infrastructure / application/stores；domain 不得依赖 infrastructure / application；' +
      'infrastructure 不得依赖 application（含 stores）。' +
      '请改走 hooks / application 用例 / domain / 注入端口，详见 docs/standards/coding-conventions.md「分层边界」。',
  )
  process.exit(1)
}

console.log(
  `[import-boundaries] OK：扫描 ${current.size} 个违规文件 / ${countHits(current)} 条命中，` +
    `均在基线内（基线 ${baselineFiles} 个文件 / ${baselineEntries} 条）`,
)
if (stale.length > 0) {
  console.error(
    `[import-boundaries] 基线有 ${stale.length} 条已不再命中，请运行 --update-baseline 收紧。`,
  )
  process.exitCode = 1
}
