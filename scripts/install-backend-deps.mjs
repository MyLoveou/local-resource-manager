/**
 * 后端依赖安装的唯一入口（CI / 发版 / 本机都用它）。
 *
 * 为什么不是直接 `pip install -r requirements.txt`：
 * 1) 发版可复现：锁文件（requirements.lock / requirements-dev.lock）由
 *    apps/backend/scripts/lock_requirements.py 从已装版本反推生成，装的是精确版本；
 * 2) infra 随包：infra 的 wheel vendoring 在 apps/backend/vendor/infra，
 *    靠 `--find-links` 装，构建机不需要 D:\Project\infra 源码树、也不依赖 editable；
 * 3) 装完自检：infra 的模块必须真的 import 得动，否则 fail —— 这正是发布包
 *    "静默少两个渠道" 的根因（见 06-engineering-process.md F2）。
 *
 * 用法：
 *   node scripts/install-backend-deps.mjs                 # 用 apps/backend/.venv
 *   node scripts/install-backend-deps.mjs --dev           # + dev/packaging 锁（测试/冻结）
 *   node scripts/install-backend-deps.mjs --python python # CI 的系统 python（先建好 venv）
 *   node scripts/install-backend-deps.mjs --dry-run       # 只解析不安装（离线也能跑）
 */
import { spawnSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const BACKEND = join(ROOT, 'apps/backend')
const VENDOR = join(BACKEND, 'vendor/infra')
const IS_WIN = process.platform === 'win32'

const args = process.argv.slice(2)
const flag = (name) => args.includes(`--${name}`)
const value = (name, fallback) => {
  const i = args.indexOf(`--${name}`)
  return i >= 0 && args[i + 1] ? args[i + 1] : fallback
}

const python =
  value('python', null) ??
  (IS_WIN ? join(BACKEND, '.venv/Scripts/python.exe') : join(BACKEND, '.venv/bin/python'))
const dryRun = flag('dry-run')
const dev = flag('dev')

const INFRA_PROBE = [
  'import infra',
  'import infra.platforms',
  'import infra.platforms.comics',
  'import infra.platforms.novels',
  'import infra.platforms.ciweimao.api',
  'import infra.platforms.fanqie.api',
  'import infra.platforms.qidian.api',
  'print("infra", infra.__file__)',
].join('\n')

function run(label, command, cliArgs, opts = {}) {
  console.log(`\n==> ${label}\n    ${command} ${cliArgs.join(' ')}`)
  const result = spawnSync(command, cliArgs, {
    cwd: ROOT,
    stdio: 'inherit',
    shell: IS_WIN && command === 'python',
    ...opts,
  })
  if (result.error) throw new Error(`${label} 启动失败: ${result.error.message}`)
  if (result.status !== 0) throw new Error(`${label} 失败（exit ${result.status}）`)
}

if (!existsSync(python)) {
  console.error(`[deps] 找不到 python：${python}`)
  console.error(
    '[deps] 先建 venv：python -m venv apps/backend/.venv && node scripts/install-backend-deps.mjs --python apps/backend/.venv/Scripts/python.exe',
  )
  process.exit(2)
}
if (!existsSync(VENDOR)) {
  console.error(`[deps] 缺少 vendored infra wheel 目录：${VENDOR}`)
  process.exit(2)
}
const wheels = (await import('node:fs')).readdirSync(VENDOR).filter((f) => f.endsWith('.whl'))
if (wheels.length === 0) {
  console.error(`[deps] ${VENDOR} 里没有 .whl`)
  process.exit(2)
}

const pipArgs = [
  '-m',
  'pip',
  'install',
  '--disable-pip-version-check',
  '--find-links',
  'apps/backend/vendor/infra',
  '-r',
  'apps/backend/requirements.lock',
]
if (dev) pipArgs.push('-r', 'apps/backend/requirements-dev.lock')
if (dryRun) pipArgs.push('--dry-run')
// 离线自足性检查：--no-index 时只有 lock + vendor 参与解析
if (flag('no-index')) pipArgs.push('--no-index')

try {
  run('安装后端依赖（lock）', python, pipArgs, { shell: false })

  if (!dryRun) {
    // 装完自检：infra 的懒加载模块树必须 import 得动，发布包才有这两个渠道
    run('校验 infra 可导入', python, ['-c', INFRA_PROBE], { shell: false })
  } else {
    console.log('\n[deps] --dry-run：跳过 infra 导入自检')
  }
  console.log('\n[deps] OK')
} catch (error) {
  console.error(`\n[deps] FAIL: ${error instanceof Error ? error.message : error}`)
  process.exit(1)
}
