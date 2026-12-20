/**
 * 从后端 FastAPI 的 app.openapi() 生成渲染进程可用的 API 类型声明。
 *
 * 来源：apps/backend/app/main.py 的 app
 * 产物：apps/desktop/src/renderer/src/domain/api-schema.d.ts
 *
 * 用法：
 *   node scripts/gen-api-types.mjs           生成/覆盖产物
 *   node scripts/gen-api-types.mjs --check   重新生成并与现有文件比较（不一致 → 退出 1）
 *
 * 优先调用 openapi-typescript；若未安装或加载失败，退回内置的极简生成器
 * （只覆盖 components.schemas 的 object/string/number/boolean/array/ref）。
 */
import { spawnSync } from 'node:child_process'
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const DESKTOP = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const REPO = resolve(DESKTOP, '..', '..')
const BACKEND = join(REPO, 'apps', 'backend')
const OUTPUT = join(DESKTOP, 'src', 'renderer', 'src', 'domain', 'api-schema.d.ts')
const CHECK = process.argv.includes('--check')

const HEADER = [
  '// 自动生成，勿手改；来源 apps/backend/app/main.py',
  '// 生成：pnpm --filter desktop openapi:types',
  '// 校验：pnpm --filter desktop openapi:check',
  '// @generated',
].join('\n')

const PYTHON_CODE =
  'import json,sys; from app.main import app; sys.stdout.write(json.dumps(app.openapi()))'

function fail(message) {
  console.error(`[openapi] FAIL：${message}`)
  process.exit(1)
}

function findPython() {
  if (process.env.PYTHON) return process.env.PYTHON
  // 与 scripts/release.mjs 保持一致：优先使用后端 venv
  const venv =
    process.platform === 'win32'
      ? join(BACKEND, '.venv', 'Scripts', 'python.exe')
      : join(BACKEND, '.venv', 'bin', 'python')
  if (existsSync(venv)) return venv
  console.warn(`[openapi] 未找到后端 venv（${venv}），回退到 PATH 中的 python`)
  return 'python'
}

function loadSchema() {
  const python = findPython()
  const result = spawnSync(python, ['-c', PYTHON_CODE], {
    cwd: BACKEND,
    encoding: 'utf8',
    maxBuffer: 64 * 1024 * 1024,
    env: { ...process.env, PYTHONIOENCODING: 'utf-8', PYTHONWARNINGS: 'ignore' },
  })
  if (result.error) fail(`无法启动 Python（${python}）：${result.error.message}`)
  if (result.status !== 0) {
    const stderr = (result.stderr || '').trim().split(/\r?\n/).slice(-15).join('\n')
    fail(`提取 OpenAPI 失败（exit ${result.status}）：\n${stderr}`)
  }
  const stdout = result.stdout.trim()
  if (!stdout) fail('Python 未输出 OpenAPI JSON')
  try {
    return JSON.parse(stdout)
  } catch {
    // 极少数情况下 app 导入阶段会向 stdout 打印内容，退化为截取首尾大括号
    const start = stdout.indexOf('{')
    const end = stdout.lastIndexOf('}')
    if (start === -1 || end <= start) fail('OpenAPI 输出不是合法 JSON')
    try {
      return JSON.parse(stdout.slice(start, end + 1))
    } catch (error) {
      fail(`OpenAPI JSON 解析失败：${error.message}`)
    }
  }
}

async function generateWithOpenapiTypescript(schema) {
  const esm = join(DESKTOP, 'node_modules', 'openapi-typescript', 'dist', 'index.mjs')
  if (!existsSync(esm)) throw new Error('未安装 openapi-typescript')
  const mod = await import(pathToFileURL(esm).href)
  const openapiTS = mod.default
  if (typeof openapiTS !== 'function' || typeof mod.astToString !== 'function') {
    throw new Error('openapi-typescript 导出不符合预期')
  }
  const ast = await openapiTS(schema)
  return mod.astToString(ast)
}

// ---- fallback：极简 schema -> interface（不依赖第三方包） ----

function identifier(name) {
  const cleaned = String(name).replace(/[^A-Za-z0-9_$]/g, '_')
  return /^[0-9]/.test(cleaned) ? `_${cleaned}` : cleaned || 'Unnamed'
}

function refName(ref) {
  return identifier(String(ref).split('/').pop())
}

function propertyKey(name) {
  return /^[A-Za-z_$][A-Za-z0-9_$]*$/.test(name) ? name : JSON.stringify(name)
}

function literal(value) {
  return typeof value === 'string' ? JSON.stringify(value) : String(value)
}

function tsType(schema) {
  if (!schema || typeof schema !== 'object') return 'unknown'
  if (schema.$ref) return refName(schema.$ref)
  if (Array.isArray(schema.oneOf)) return schema.oneOf.map(tsType).join(' | ')
  if (Array.isArray(schema.anyOf)) return schema.anyOf.map(tsType).join(' | ')
  if (Array.isArray(schema.allOf)) return schema.allOf.map(tsType).join(' & ')
  if (Array.isArray(schema.enum) && schema.enum.length > 0) {
    return schema.enum.map(literal).join(' | ')
  }
  const type = Array.isArray(schema.type)
    ? (schema.type.find((item) => item !== 'null') ?? schema.type[0])
    : schema.type
  let result
  switch (type) {
    case 'string':
      result = 'string'
      break
    case 'integer':
    case 'number':
      result = 'number'
      break
    case 'boolean':
      result = 'boolean'
      break
    case 'null':
      result = 'null'
      break
    case 'array': {
      const item = tsType(schema.items)
      result = /[|&]/.test(item) ? `Array<${item}>` : `${item}[]`
      break
    }
    case 'object':
      if (schema.additionalProperties && typeof schema.additionalProperties === 'object') {
        result = `Record<string, ${tsType(schema.additionalProperties)}>`
      } else {
        result = 'Record<string, unknown>'
      }
      break
    default:
      result = 'unknown'
  }
  const nullable =
    schema.nullable === true || (Array.isArray(schema.type) && schema.type.includes('null'))
  return nullable && result !== 'null' ? `${result} | null` : result
}

function generateFallback(schema) {
  const schemas = schema.components?.schemas ?? {}
  const blocks = []
  for (const name of Object.keys(schemas).sort()) {
    const item = schemas[name]
    const tsName = identifier(name)
    const description = item?.description
      ? `/** ${String(item.description).replace(/\*\//g, '* /')} */\n`
      : ''
    if (item?.type === 'object' && item.properties && Object.keys(item.properties).length > 0) {
      const required = new Set(item.required ?? [])
      const lines = Object.entries(item.properties).map(([key, prop]) => {
        const optional = required.has(key) ? '' : '?'
        return `  ${propertyKey(key)}${optional}: ${tsType(prop)}`
      })
      blocks.push(`${description}export interface ${tsName} {\n${lines.join('\n')}\n}`)
    } else {
      blocks.push(`${description}export type ${tsName} = ${tsType(item)}`)
    }
  }
  return [
    '// fallback 生成器（openapi-typescript 不可用）：仅覆盖 components.schemas，',
    '// 支持 object/string/number/boolean/array/ref，paths 与复杂组合类型未生成。',
    '',
    blocks.join('\n\n'),
  ].join('\n')
}

// ---- 主流程 ----

const schema = loadSchema()
const pathCount = Object.keys(schema.paths ?? {}).length
const schemaCount = Object.keys(schema.components?.schemas ?? {}).length

let body
try {
  body = await generateWithOpenapiTypescript(schema)
  if (!body || body.trim().length === 0) throw new Error('openapi-typescript 输出为空')
} catch (error) {
  console.warn(`[openapi] openapi-typescript 不可用（${error.message}），使用内置 fallback 生成`)
  body = generateFallback(schema)
}

// 统一走 Prettier，避免 `prettier --check`（format:check）与生成物互相打架
async function formatWithPrettier(text) {
  try {
    const entry = join(DESKTOP, 'node_modules', 'prettier', 'index.mjs')
    if (!existsSync(entry)) return text
    const mod = await import(pathToFileURL(entry).href)
    const format = mod.format ?? mod.default?.format
    if (typeof format !== 'function') return text
    // 程序化 API 不会自动读取 .prettierrc.json，需显式解析，保证与 CLI 输出一致
    const config = (await mod.resolveConfig?.(OUTPUT)) ?? {}
    return await format(text, { ...config, filepath: OUTPUT })
  } catch (error) {
    console.warn(`[openapi] Prettier 格式化跳过：${error.message}`)
    return text
  }
}

const contents = await formatWithPrettier(`${HEADER}\n\n${body.trimEnd()}\n`)

function normalize(text) {
  return text
    .replace(/^\uFEFF/, '')
    .replace(/\r\n/g, '\n')
    .trimEnd()
}

if (CHECK) {
  if (!existsSync(OUTPUT)) {
    fail(`生成文件不存在：${OUTPUT}；先运行 pnpm --filter desktop openapi:types`)
  }
  const existing = readFileSync(OUTPUT, 'utf8')
  if (normalize(existing) !== normalize(contents)) {
    const existingLines = normalize(existing).split('\n')
    const nextLines = normalize(contents).split('\n')
    const limit = Math.max(existingLines.length, nextLines.length)
    let firstDiff = -1
    for (let i = 0; i < limit; i += 1) {
      if (existingLines[i] !== nextLines[i]) {
        firstDiff = i + 1
        break
      }
    }
    fail(
      `生成文件与后端 OpenAPI 不一致（第 ${firstDiff} 行起；` +
        `现有 ${existingLines.length} 行，重新生成 ${nextLines.length} 行）。` +
        '请运行 pnpm --filter desktop openapi:types 并提交更新。',
    )
  }
  console.log(`[openapi] OK：类型声明与后端一致（${existing.split('\n').length} 行）`)
  process.exit(0)
}

mkdirSync(dirname(OUTPUT), { recursive: true })
writeFileSync(OUTPUT, contents, 'utf8')
const bytes = Buffer.byteLength(contents, 'utf8')
console.log(
  `[openapi] 已生成 ${OUTPUT}（${bytes} 字节 / ${contents.split('\n').length - 1} 行；` +
    `paths ${pathCount}，schemas ${schemaCount}）`,
)
