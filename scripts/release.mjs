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

// 生产签名硬门禁：CI 在 GitHub secrets 配了证书时设 RELEASE_REQUIRE_SIGNATURE=1
// （见 .github/workflows/release-windows.yml）。不设时保持「无证书也能本地出包」的
// 旧路径——产物未签名、app-update.yml 没有 publisherName，安装版自动更新 fail-closed。
const REQUIRE_SIGNATURE = process.env.RELEASE_REQUIRE_SIGNATURE === '1'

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

// 与 electron-builder 的 Windows 签名器相同的优先级：WIN_CSC_* 优先，其次 CSC_*。
// 这里只做早失败检查；真正的签名由 electron-builder 完成，签名是否有效由
// verify-release --require-signature 校验 Authenticode + app-update.yml publisherName。
if (REQUIRE_SIGNATURE) {
  const cscLink = (process.env.WIN_CSC_LINK ?? process.env.CSC_LINK ?? '').trim()
  const cscPassword = (process.env.WIN_CSC_KEY_PASSWORD ?? process.env.CSC_KEY_PASSWORD ?? '').trim()
  if (!cscLink) {
    console.error('\n[release] RELEASE_REQUIRE_SIGNATURE=1 但未设置 WIN_CSC_LINK/CSC_LINK（PFX 路径/base64/URL）')
    process.exit(1)
  }
  if (!cscPassword) {
    console.error('\n[release] RELEASE_REQUIRE_SIGNATURE=1 但未设置 WIN_CSC_KEY_PASSWORD/CSC_KEY_PASSWORD')
    process.exit(1)
  }
}

const python = venvPython()

try {
  console.log('==> 清理旧产物')
  for (const dir of ['release', 'apps/backend/build', 'apps/backend/dist']) {
    rmSync(join(ROOT, dir), { recursive: true, force: true })
  }

  run('桌面端门禁', 'pnpm', ['check:desktop'])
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
  // 冻结产物先自检（infra 渠道/启动/迁移），再进 10 分钟的 electron-builder：
  // 发布包少渠道、起不来这类问题不该等到打包最后一步才暴露。
  run('冻结后端自检', 'node', [join(ROOT, 'scripts/verify-release.mjs'), '--backend-only'])
  // electron-builder 生成 NSIS 卸载器时会在输出目录里执行临时安装包；
  // 仓库路径含中文时这一步会失败（exit 2），所以先输出到同盘的 ASCII 目录再搬回。
  const stage = join(dirname(ROOT), '.lrm-release-out')
  rmSync(stage, { recursive: true, force: true })
  mkdirSync(stage, { recursive: true })
  const builderArgs = [
    'exec', 'electron-builder', '--win', '--x64', '--publish', 'never',
    `--config.directories.output=${stage.replace(/\\/g, '/')}`,
  ]
  // 只在配置了真实证书的路径上强制签名：没证书的本地构建仍允许未签名产物（更新停用）。
  // 不强制时 electron-builder 的签错/缺凭据可能只记一条 warning 然后出无签名包。
  if (REQUIRE_SIGNATURE) builderArgs.push('--config.forceCodeSigning=true')
  run('打包安装包', 'pnpm', builderArgs, { cwd: join(ROOT, 'apps/desktop') })
  const releaseDir = join(ROOT, 'release')
  mkdirSync(releaseDir, { recursive: true })
  for (const entry of readdirSync(stage)) {
    rmSync(join(releaseDir, entry), { recursive: true, force: true })
    renameSync(join(stage, entry), join(releaseDir, entry))
  }
  rmSync(stage, { recursive: true, force: true })
  run('校验产物', 'node', [
    join(ROOT, 'scripts/verify-release.mjs'),
    ...(REQUIRE_SIGNATURE ? ['--require-signature'] : []),
  ])
  console.log('\n==> 发布完成：release/')
} catch (error) {
  console.error(`\n[release] 失败：${error.message}`)
  process.exit(1)
}
