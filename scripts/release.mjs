/**
 * Windows 发布编排（组合根）：
 * 门禁 → 前端构建 → 后端冻结 → electron-builder → 校验（产物/冒烟/SHA256）。
 * 任一步失败即非零退出。
 */
import { spawnSync } from 'node:child_process'
import { existsSync, mkdirSync, readdirSync, renameSync, rmSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const IS_WIN = process.platform === 'win32'

// electron-builder downloads Electron from GitHub by default, which is often
// slow or blocked on Windows. Keep the build reproducible with the mirror used
// by this project, while allowing an explicit override.
// 镜像只在本地（国内网络）使用：GitHub Actions 直连下载更快，强行走镜像反而超时
const USE_CN_MIRROR = IS_WIN && !process.env.CI
if (USE_CN_MIRROR && !process.env.ELECTRON_MIRROR) {
  process.env.ELECTRON_MIRROR = 'https://npmmirror.com/mirrors/electron/'
}

// electron-builder 还会从 GitHub 拉 winCodeSign / nsis 等工具包，国内同样会超时
if (USE_CN_MIRROR && !process.env.ELECTRON_BUILDER_BINARIES_MIRROR) {
  process.env.ELECTRON_BUILDER_BINARIES_MIRROR =
    'https://npmmirror.com/mirrors/electron-builder-binaries/'
}

function run(label, command, args, opts = {}) {
  console.log(`\n==> ${label}`)
  const result = spawnSync(command, args, {
    cwd: ROOT,
    stdio: 'inherit',
    shell: IS_WIN,
    ...opts,
  })
  if (result.error) {
    throw new Error(`${label} 启动失败: ${result.error.message}`)
  }
  if (result.status !== 0) {
    throw new Error(`${label} 失败（exit ${result.status}）`)
  }
}

function venvPython() {
  if (process.env.PYTHON) return process.env.PYTHON
  const candidate = IS_WIN
    ? join(ROOT, 'apps/backend/.venv/Scripts/python.exe')
    : join(ROOT, 'apps/backend/.venv/bin/python')
  if (!existsSync(candidate)) {
    throw new Error(`未找到后端 venv：${candidate}（先跑 pnpm backend:install）`)
  }
  return candidate
}

const python = venvPython()

try {
  console.log('==> 清理旧产物')
  for (const dir of ['release', 'apps/backend/build', 'apps/backend/dist']) {
    rmSync(join(ROOT, dir), { recursive: true, force: true })
  }

  run('类型检查', 'pnpm', ['--filter', 'desktop', 'typecheck'])
  run('文件规模', 'pnpm', ['check:file-size'])
  run('SFC 块检查', 'pnpm', ['check:sfc-blocks'])
  run('i18n 边界', 'pnpm', ['check:i18n-usage'])
  run('前端测试', 'pnpm', ['--filter', 'desktop', 'test'])
  run('Lint', 'pnpm', ['--filter', 'desktop', 'lint'])
  run('后端测试', python, ['-m', 'pytest', '-q', 'tests'], {
    cwd: join(ROOT, 'apps/backend'),
    shell: false,
  })
  run('前端构建', 'pnpm', ['--filter', 'desktop', 'build'])
  run(
    '冻结后端',
    python,
    [
      '-m',
      'PyInstaller',
      '--noconfirm',
      '--clean',
      '--distpath',
      join(ROOT, 'apps/backend/dist'),
      '--workpath',
      join(ROOT, 'apps/backend/build'),
      join(ROOT, 'apps/backend/packaging/backend.spec'),
    ],
    { shell: false }
  )
  run('ffprobe', 'node', [join(ROOT, 'scripts/copy-ffprobe.mjs')])
  // electron-builder 生成 NSIS 卸载器时会在输出目录里执行临时安装包；
  // 仓库路径含中文时这一步会失败（exit 2），所以先输出到同盘的 ASCII 目录再搬回。
  const stage = join(dirname(ROOT), '.lrm-release-out')
  rmSync(stage, { recursive: true, force: true })
  mkdirSync(stage, { recursive: true })
  run(
    '打包安装包',
    'pnpm',
    ['exec', 'electron-builder', '--win', '--x64', '--publish', 'never',
     `--config.directories.output=${stage.replace(/\\/g, '/')}`],
    { cwd: join(ROOT, 'apps/desktop') }
  )
  const releaseDir = join(ROOT, 'release')
  mkdirSync(releaseDir, { recursive: true })
  for (const entry of readdirSync(stage)) {
    rmSync(join(releaseDir, entry), { recursive: true, force: true })
    renameSync(join(stage, entry), join(releaseDir, entry))
  }
  rmSync(stage, { recursive: true, force: true })
  run('校验产物', 'node', [join(ROOT, 'scripts/verify-release.mjs')])
  console.log('\n==> 发布完成：release/')
} catch (error) {
  console.error(`\n[release] 失败：${error.message}`)
  process.exit(1)
}
