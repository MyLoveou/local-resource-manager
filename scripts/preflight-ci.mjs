#!/usr/bin/env node
/**
 * CI 预检（快档）：在本地复现最容易在 GitHub Windows runner 上翻车的三类差异。
 *
 * 1. 换行：工作区文本文件出现 CRLF（runner 默认 core.autocrlf=true 时最容易发生）
 * 2. 数据：apps/backend/app/prompts/data/*.json 必须被 git 跟踪（否则 CI 没有种子数据）
 * 3. 路径：TEMP 指向 SUBST 盘符，模拟 runner 的短路径/别名路径，跑路径敏感测试
 *
 * 用法：pnpm preflight:ci
 */
import { execFileSync, spawnSync } from 'node:child_process'
import { existsSync, mkdirSync, readFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const failures = []
const notes = []

function fail(message) {
  failures.push(message)
}

function git(args, options = {}) {
  return execFileSync('git', args, { cwd: ROOT, encoding: 'utf8', ...options })
}

function checkEol() {
  const allowed = /\.(ps1|bat|cmd|sln|ico|png|jpg|jpeg|gif|webp|woff2?|ttf|exe|dll)$/i
  const output = git(['ls-files', '--eol'])
  const bad = []
  for (const line of output.split(/\r?\n/)) {
    if (!line.trim()) continue
    const [meta, file] = line.split('\t')
    if (!file) continue
    const match = meta.match(/^i\/(\S+)\s+w\/(\S+)\s+attr\/(.*)$/)
    if (!match) continue
    const [, index] = match
    if (allowed.test(file)) continue
    // 只检查 index：CI checkout 会按 .gitattributes 重新落盘，工作区 CRLF 不一定会进 CI。
    if (index === 'crlf' || index === 'mixed') bad.push(`${file} (i/${index})`)
  }
  if (bad.length > 0) {
    fail(`发现 CRLF 文本文件 ${bad.length} 个，例如：\n  ${bad.slice(0, 10).join('\n  ')}`)
  } else {
    notes.push('换行检查通过（无 CRLF/mixed）')
  }
}

function checkPromptData() {
  const files = git(['ls-files', 'apps/backend/app/prompts/data'])
    .split(/\r?\n/)
    .filter((line) => line.endsWith('.json'))
  if (files.length < 15) {
    fail(`提示词种子数据只跟踪了 ${files.length} 个 JSON（期望 15 个）`)
  } else {
    notes.push(`提示词种子数据已跟踪（${files.length} 个 JSON）`)
  }

  const specPath = join(ROOT, 'apps/backend/packaging/backend.spec')
  const spec = readFileSync(specPath, 'utf8')
  if (!spec.includes('app/prompts/data') && !spec.includes("'prompts' / 'data'")) {
    fail('apps/backend/packaging/backend.spec 的 datas 未包含 app/prompts/data，安装包会缺提示词库')
  } else {
    notes.push('backend.spec 已包含提示词数据')
  }
}

function findFreeDrive() {
  for (const letter of 'STUVWXYZ') {
    const drive = `${letter}:`
    if (!existsSync(`${drive}\\`)) return drive
  }
  return null
}

function runPathTests() {
  const drive = findFreeDrive()
  if (!drive) {
    fail('找不到空闲盘符做 SUBST 短路径模拟')
    return
  }
  const tempRoot = join(ROOT, 'temp', 'preflight-temp')
  mkdirSync(tempRoot, { recursive: true })
  try {
    execFileSync('subst', [drive, tempRoot], { cwd: ROOT, stdio: 'pipe' })
  } catch (error) {
    fail(`创建 SUBST ${drive} 失败：${error.message}`)
    return
  }

  const python = join(ROOT, 'apps/backend/.venv/Scripts/python.exe')
  if (!existsSync(python)) {
    fail('缺少 apps/backend/.venv，无法跑路径敏感测试')
    execFileSync('subst', [drive, '/d'], { cwd: ROOT, stdio: 'pipe' })
    return
  }

  const tests = [
    'test_series_ingest.py',
    'test_import_rules_e2e.py',
    'test_library_covers.py',
    'test_relocate.py',
    'test_health_fix.py',
    'test_prompts.py',
  ].map((name) => join('apps/backend/tests', name))

  const result = spawnSync(python, ['-m', 'pytest', ...tests, '-q'], {
    cwd: ROOT,
    env: { ...process.env, TEMP: `${drive}\\`, TMP: `${drive}\\` },
    encoding: 'utf8',
    stdio: 'pipe',
  })
  try {
    execFileSync('subst', [drive, '/d'], { cwd: ROOT, stdio: 'pipe' })
  } catch {
    // SUBST 可能已被系统释放
  }
  if (result.status !== 0) {
    const tail = `${result.stdout ?? ''}\n${result.stderr ?? ''}`.trim().split(/\r?\n/).slice(-30)
    fail(`SUBST 路径敏感测试失败（TEMP=${drive}\\）：\n${tail.join('\n')}`)
  } else {
    notes.push(`SUBST 路径敏感测试通过（TEMP=${drive}\\，${tests.length} 个文件）`)
  }
}

checkEol()
checkPromptData()
runPathTests()

for (const note of notes) console.log(`✓ ${note}`)
if (failures.length > 0) {
  console.error('\n✗ CI 预检未通过：')
  for (const failure of failures) console.error(`- ${failure}`)
  process.exit(1)
}
console.log('\nCI 预检通过。')
