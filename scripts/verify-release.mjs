/**
 * 发布产物校验：产物存在/版本命名 → 冻结后端启动 + /health 冒烟 → SHA256SUMS。
 *
 * 2026-12-12（F7）补齐的检查：
 *   - infra 渠道：冻结后端必须 `--check-infra` 通过（infra/infracomic 两个渠道
 *     曾因 PyInstaller 未收集 infra 而在发布包里静默消失）
 *   - 差分更新：latest.yml 引用的安装包必须有 .blockmap
 *   - 签名：安装包/后端/exe 的 Authenticode 状态（默认告警，--require-signature 变硬门禁）
 *   - tag↔版本：tag/CI ref 与 apps/desktop/package.json version 必须一致
 *   - 安装冒烟：NSIS 静默安装到临时目录 → 装好的后端 --check-infra → 真启动一次
 *     Electron（日志落盘即证据）→ 静默卸载 → 校验无残留（防止"装完打不开"和
 *     "卸载留目录"这两类只在用户机器上暴露的问题）
 *
 * 用法：
 *   node scripts/verify-release.mjs                    # 全量（release/ 下产物 + 安装冒烟）
 *   node scripts/verify-release.mjs --backend-only     # 只校验冻结后端（冻结后本地快速跑）
 *   node scripts/verify-release.mjs --skip-install-smoke
 *   node scripts/verify-release.mjs --skip-launch-smoke
 *   node scripts/verify-release.mjs --require-signature  # CI 打开代码签名后启用
 * 退出码 0=通过；非 0=失败。
 */
import { spawn, spawnSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import {
  createReadStream,
  existsSync,
  mkdtempSync,
  readFileSync,
  readdirSync,
  rmSync,
  statSync,
  writeFileSync,
} from 'node:fs'
import { createServer } from 'node:net'
import { homedir, tmpdir } from 'node:os'
import { basename, dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const VERSION = JSON.parse(readFileSync(join(ROOT, 'apps/desktop/package.json'), 'utf8')).version
const args = process.argv.slice(2)
const has = (flag) => args.includes(`--${flag}`)
const BACKEND_ONLY = has('backend-only')
const SKIP_INSTALL_SMOKE = has('skip-install-smoke')
const SKIP_LAUNCH_SMOKE = has('skip-launch-smoke')
const REQUIRE_SIGNATURE = has('require-signature')

const RELEASE = join(ROOT, 'release')
const SETUP = join(RELEASE, `local-resource-manager-${VERSION}-win-x64-setup.exe`)
const BLOCKMAP = `${SETUP}.blockmap`
const ZIP = join(RELEASE, `local-resource-manager-${VERSION}-win-x64.zip`)
const UNPACKED = join(RELEASE, 'win-unpacked')
const ASAR = join(UNPACKED, 'resources', 'app.asar')
const UNPACKED_EXE = join(UNPACKED, 'local-resource-manager.exe')
// --backend-only 直接看 PyInstaller 产物（pnpm backend:freeze 之后就能跑）
const BACKEND_DIR = BACKEND_ONLY
  ? join(ROOT, 'apps/backend/dist/source-manager-backend')
  : join(UNPACKED, 'resources', 'backend')
const BACKEND = join(BACKEND_DIR, 'source-manager-backend.exe')
const LATEST = join(RELEASE, 'latest.yml')
const APP_UPDATE = join(UNPACKED, 'resources', 'app-update.yml')
const FFPROBE = join(UNPACKED, 'resources', 'ffprobe', 'ffprobe.exe')
const SUMS = join(RELEASE, 'SHA256SUMS.txt')

// 冻结包里必须存在的 infra 数据文件（.py 在 exe 的 PYZ 里，用 --check-infra 验）
const INFRA_DATA = [
  'infra/platforms/fanqie/charset.json',
  'infra/platforms/rules/sources/ehentai.json',
  'infra/platforms/douyin/token_config.json',
]

let failed = false
let warned = false
function fail(message) {
  failed = true
  console.error(`[verify] FAIL: ${message}`)
}
function warn(message) {
  warned = true
  console.warn(`[verify] WARN: ${message}`)
}
function ok(message) {
  console.log(`[verify] OK   ${message}`)
}

function assertFile(path, minBytes) {
  if (!existsSync(path)) {
    fail(`缺少产物 ${path}`)
    return false
  }
  const size = statSync(path).size
  if (size < minBytes) {
    fail(`产物过小 ${path}（${size} bytes < ${minBytes}）`)
    return false
  }
  console.log(`[verify] OK ${basename(path)} (${(size / 1024 / 1024).toFixed(1)} MB)`)
  return true
}

function freePort() {
  return new Promise((resolvePort, reject) => {
    const server = createServer()
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address()
      server.close(() => resolvePort(port))
    })
    server.on('error', reject)
  })
}

async function waitHealth(url, timeoutMs) {
  const deadline = Date.now() + timeoutMs
  while (Date.now() < deadline) {
    try {
      const res = await fetch(url)
      if (res.status === 200) return true
    } catch {
      /* 未就绪，继续轮询 */
    }
    await new Promise((r) => setTimeout(r, 300))
  }
  return false
}

/** 冻结后端自检：infra 渠道的懒加载模块是否真的在包里。 */
async function checkInfraInFrozen() {
  if (!existsSync(BACKEND)) {
    fail(`缺少冻结后端 ${BACKEND}`)
    return false
  }
  const proc = spawnSync(BACKEND, ['--check-infra'], {
    cwd: dirname(BACKEND),
    encoding: 'utf8',
    timeout: 180_000,
    env: { ...process.env, PYTHONIOENCODING: 'utf-8', PYTHONUTF8: '1' },
    windowsHide: true,
  })
  const stdout = (proc.stdout ?? '').trim()
  const stderr = (proc.stderr ?? '').trim()
  let parsed = null
  try {
    parsed = JSON.parse(stdout.split('\n').pop() ?? '')
  } catch {
    /* 交给下面统一报错 */
  }
  if (proc.status !== 0 || !parsed?.ok) {
    fail(
      `冻结后端 --check-infra 失败（exit ${proc.status}）\n` +
        `  stdout: ${stdout.slice(-1500)}\n  stderr: ${stderr.slice(-800)}`,
    )
    return false
  }
  ok(`冻结后端 infra 渠道可 import（${Object.keys(parsed.modules).length} 个模块）`)
  for (const rel of INFRA_DATA) {
    const path = join(BACKEND_DIR, '_internal', ...rel.split('/'))
    if (!existsSync(path)) fail(`冻结包缺少 infra 数据文件 _internal/${rel}`)
  }
  return true
}

async function smokeFrozenBackend() {
  // 放在 release/ 下而不是系统临时目录：受限环境里子进程对 %TEMP% 可能没有写权限，
  // 会让冻结后端在创建日志目录时以 WinError 5 失败。
  const dir = mkdtempSync(join(BACKEND_ONLY ? join(ROOT, 'apps/backend') : RELEASE, '.verify-'))
  const port = await freePort()
  const dbPath = join(dir, 'library.db')
  const child = spawn(BACKEND, ['--host', '127.0.0.1', '--port', String(port), '--no-access-log'], {
    cwd: dirname(BACKEND),
    env: {
      ...process.env,
      BACKEND_DB_PATH: dbPath,
      LOG_DIR: join(dir, 'logs'),
      BACKEND_TOKEN: 'verify-token',
      BACKEND_VERSION: VERSION,
      PYTHONIOENCODING: 'utf-8',
      PYTHONUTF8: '1',
    },
    stdio: ['ignore', 'pipe', 'pipe'],
    windowsHide: true,
  })
  let output = ''
  child.stdout.on('data', (data) => {
    output += data.toString()
  })
  child.stderr.on('data', (data) => {
    output += data.toString()
  })

  try {
    const healthy = await waitHealth(`http://127.0.0.1:${port}/health`, 30000)
    if (!healthy) {
      fail(`冻结后端 /health 未在 30s 内返回 200\n${output.slice(-4000)}`)
      return false
    }
    if (!existsSync(dbPath) || statSync(dbPath).size === 0) {
      fail('冻结后端未创建数据库（migrations 未执行）')
      return false
    }
    console.log(
      `[verify] OK 冻结后端 /health 200，DB ${(statSync(dbPath).size / 1024).toFixed(0)} KB`,
    )
    return true
  } finally {
    child.kill()
    await new Promise((r) => {
      if (child.exitCode !== null) return r()
      const timer = setTimeout(r, 5000)
      child.once('exit', () => {
        clearTimeout(timer)
        r()
      })
    })
    rmSync(dir, { recursive: true, force: true })
  }
}

/** tag / CI ref ↔ package.json version。工作树没有 tag 时只告警。 */
function checkTagMatchesVersion() {
  const candidates = [process.env.RELEASE_TAG, process.env.GITHUB_REF_NAME].filter(Boolean)
  if (candidates.length === 0) {
    const described = spawnSync('git', ['describe', '--tags', '--exact-match', 'HEAD'], {
      cwd: ROOT,
      encoding: 'utf8',
    })
    if (described.status === 0) candidates.push(described.stdout.trim())
  }
  if (candidates.length === 0) {
    warn(`无法校验 tag↔版本：当前 commit 无 tag（package.json ${VERSION}）；发版时由 CI tag 校验`)
    return
  }
  for (const tag of candidates) {
    const normalized = tag.replace(/^refs\/tags\//, '')
    if (normalized === VERSION || normalized === `v${VERSION}`) {
      ok(`tag ${normalized} 与 package.json 版本 ${VERSION} 一致`)
    } else {
      fail(`tag ${normalized} 与 package.json 版本 ${VERSION} 不一致（发版必须从 tag 构建）`)
    }
  }
}

/** Authenticode 签名状态：默认告警；--require-signature 时变硬门禁。 */
function checkSignatures() {
  if (process.platform !== 'win32') {
    warn('非 Windows，跳过 Authenticode 检查')
    return
  }
  const targets = [SETUP, BACKEND, UNPACKED_EXE].filter((p) => existsSync(p))
  if (targets.length === 0) return
  const script = [
    `$targets = @(${targets.map((p) => `'${p.replace(/'/g, "''")}'`).join(',')})`,
    '$out = foreach ($t in $targets) {',
    '  $s = Get-AuthenticodeSignature -LiteralPath $t',
    '  [pscustomobject]@{ path = $t; status = [string]$s.Status; signer = if ($s.SignerCertificate) { $s.SignerCertificate.Subject } else { $null } }',
    '}',
    '$out | ConvertTo-Json -Compress',
  ].join('\n')
  const proc = spawnSync('powershell', ['-NoProfile', '-NonInteractive', '-Command', script], {
    encoding: 'utf8',
    timeout: 120_000,
  })
  let rows = []
  try {
    rows = JSON.parse((proc.stdout ?? '').trim() || '[]')
  } catch {
    warn(`签名检查无法解析 PowerShell 输出：${(proc.stdout ?? '').slice(0, 400)}`)
    return
  }
  if (!Array.isArray(rows)) rows = [rows]
  for (const row of rows) {
    if (row.status === 'Valid') {
      ok(`签名有效 ${basename(row.path)}（${row.signer ?? 'unknown'}）`)
    } else if (REQUIRE_SIGNATURE) {
      fail(`签名无效/缺失 ${basename(row.path)}：${row.status}`)
    } else {
      warn(`未签名 ${basename(row.path)}：${row.status}（开启 --require-signature 后为硬门禁）`)
    }
  }
}

/** NSIS 安装冒烟：静默装到临时目录 → 文件齐全 → 静默卸载 → 无残留。 */
/**
 * 日志可能落在两处：默认 userData（`<appData>/local-resource-manager/logs`），
 * 或用户在设置里改过的数据根（`root.json` 指向的 `<root>/logs`）。
 */
function logDirs() {
  const appData = process.env.APPDATA ?? join(homedir(), 'AppData', 'Roaming')
  const dirs = [join(appData, 'local-resource-manager', 'logs')]
  try {
    const pointer = JSON.parse(
      readFileSync(join(appData, 'local-resource-manager', 'root.json'), 'utf8'),
    )
    if (typeof pointer?.root === 'string' && pointer.root) dirs.push(join(pointer.root, 'logs'))
  } catch {
    // 还没改过数据根
  }
  return dirs
}

/** 轮询等待 logsDir 下出现本轮启动后写过的日志文件，最多 ~20 s */
async function waitForFreshLog(dirs, since) {
  for (let i = 0; i < 40; i += 1) {
    for (const dir of dirs) {
      try {
        const fresh = readdirSync(dir).find((f) => {
          const st = statSync(join(dir, f))
          return st.isFile() && st.mtimeMs >= since
        })
        if (fresh) return `${dir}/${fresh}`
      } catch {
        // 首次运行可能还没建目录，继续等
      }
    }
    await new Promise((r) => setTimeout(r, 500))
  }
  return null
}

/** 结束进程树并等它真的退出（卸载器删文件前需要句柄释放） */
function killTree(child) {
  try {
    spawnSync('taskkill', ['/PID', String(child.pid), '/T', '/F'], {
      windowsHide: true,
      timeout: 60_000,
    })
  } catch {
    // 进程已退出
  }
  for (let i = 0; i < 40 && child.exitCode === null && !child.killed; i += 1) {
    spawnSync(process.env.COMSPEC ?? 'cmd.exe', ['/c', 'ping -n 1 -w 100 127.0.0.1'], {
      windowsHide: true,
      timeout: 5_000,
    })
  }
}

async function smokeInstaller() {
  if (process.platform !== 'win32') {
    warn('非 Windows，跳过安装冒烟')
    return
  }
  if (!existsSync(SETUP)) {
    warn(`没有安装包可测（${SETUP}），跳过安装冒烟`)
    return
  }
  const installDir = mkdtempSync(join(tmpdir(), 'lrm-install-'))
  rmSync(installDir, { recursive: true, force: true }) // NSIS 要求 /D 目录可不存在
  const run = (exe, cliArgs, timeout) =>
    spawnSync(exe, cliArgs, { encoding: 'utf8', timeout, windowsHide: true })
  try {
    const install = run(SETUP, ['/S', `/D=${installDir}`], 600_000)
    if (install.status !== 0) {
      fail(`NSIS 静默安装失败（exit ${install.status}）：${(install.stderr ?? '').slice(0, 800)}`)
      return
    }
    const appExe = join(installDir, 'local-resource-manager.exe')
    const installedBackend = join(installDir, 'resources', 'backend', 'source-manager-backend.exe')
    const uninstaller = readdirSync(installDir).find((f) => /^Uninstall .*\.exe$/i.test(f))
    if (!existsSync(appExe) || !existsSync(installedBackend) || !uninstaller) {
      fail(
        `安装后文件不全：exe=${existsSync(appExe)} backend=${existsSync(installedBackend)} uninstaller=${Boolean(uninstaller)}`,
      )
      return
    }
    ok(`NSIS 静默安装 OK（${basename(installDir)}）`)

    // 装在盘上的那份后端也要能报出渠道（asar 里的 dist 与 win-unpacked 可能不同步）
    const installedInfra = run(installedBackend, ['--check-infra'], 120_000)
    if (installedInfra.status !== 0) {
      fail(
        `安装后的后端 --check-infra 失败（exit ${installedInfra.status}）：${installedInfra.stderr?.slice(0, 400) ?? ''}`,
      )
    } else {
      ok('安装后的后端 --check-infra OK')
    }

    // 真启动一次 Electron：壳 + 随包后端 + 首次数据目录初始化（日志落盘即证据）
    if (SKIP_LAUNCH_SMOKE) {
      warn('--skip-launch-smoke：跳过安装后的启动冒烟')
    } else {
      const launchedAt = Date.now()
      // 关键：宿主/CI shell 里可能带着 ELECTRON_RUN_AS_NODE=1（本仓 agent 环境就有），
      // 那样 Electron 会退化成 Node，一启动就打印版本号退出 —— 必须剥掉再启动。
      const launchEnv = { ...process.env }
      delete launchEnv.ELECTRON_RUN_AS_NODE
      delete launchEnv.ELECTRON_NO_ATTACH_CONSOLE
      const child = spawn(appExe, [], { stdio: 'ignore', windowsHide: true, env: launchEnv })
      const alive = await new Promise((resolve) => {
        let settled = false
        const done = (value) => {
          if (!settled) {
            settled = true
            resolve(value)
          }
        }
        child.once('error', () => done(false))
        child.once('exit', () => done(false)) // 启动即退出 = 冒烟失败
        setTimeout(() => done(true), 12_000)
      })
      if (!alive) {
        // 打包态带单实例锁：用户机器上已在运行时，本次启动会被第二实例逻辑吃掉，
        // 不能据此判失败（先看是不是已有同名进程在跑）。
        const running = spawnSync(
          'tasklist',
          ['/FI', 'IMAGENAME eq local-resource-manager.exe', '/NH'],
          { encoding: 'utf8', windowsHide: true, timeout: 30_000 },
        )
        if ((running.stdout ?? '').toLowerCase().includes('local-resource-manager.exe')) {
          warn('已有本应用实例在运行（单实例锁），跳过启动冒烟判定')
        } else {
          fail('Electron 冒烟失败：安装后的主程序启动即退出')
        }
      } else {
        // 日志在本轮启动之后被写过，才算真正跑起来（而不是空壳存活）
        const logged = await waitForFreshLog(logDirs(), launchedAt)
        if (logged) ok(`Electron 冒烟 OK（进程存活且写入日志 ${logged}）`)
        else warn(`Electron 进程存活，但 20 s 内没看到新日志（${logDirs().join(' | ')}）`)
      }
      killTree(child)
    }

    const uninstall = run(join(installDir, uninstaller), ['/S'], 300_000)
    if (uninstall.status !== 0) {
      fail(`NSIS 静默卸载失败（exit ${uninstall.status}）`)
      return
    }
    for (let i = 0; i < 30 && existsSync(appExe); i += 1) {
      await new Promise((r) => setTimeout(r, 500))
    }
    if (existsSync(appExe)) {
      fail(`卸载后仍残留主程序：${appExe}`)
      return
    }
    ok('NSIS 静默卸载 OK（主程序已移除）')
  } finally {
    // 临时目录删不掉（进程句柄未释放）不影响结论，但要说出来
    try {
      rmSync(installDir, { recursive: true, force: true })
    } catch (error) {
      warn(`临时安装目录清理失败：${error instanceof Error ? error.message : String(error)}`)
    }
  }
}

function sha256(path) {
  return new Promise((resolveHash, reject) => {
    const hash = createHash('sha256')
    createReadStream(path)
      .on('data', (chunk) => hash.update(chunk))
      .on('end', () => resolveHash(hash.digest('hex')))
      .on('error', reject)
  })
}

async function main() {
  // 先清理旧校验和：失败时不得留下看似通过的旧文件
  if (!BACKEND_ONLY) rmSync(SUMS, { force: true })

  checkTagMatchesVersion()

  if (BACKEND_ONLY) {
    console.log('[verify] --backend-only：只校验冻结后端（跳过安装包/asar/最新版元数据）')
  } else {
    assertFile(SETUP, 10 * 1024 * 1024)
    assertFile(ZIP, 10 * 1024 * 1024)
    assertFile(ASAR, 1024 * 1024)
    assertFile(BACKEND, 1024 * 1024)
    assertFile(LATEST, 50)
    assertFile(APP_UPDATE, 20)
    assertFile(FFPROBE, 10 * 1024 * 1024)
    if (existsSync(LATEST)) {
      const latest = readFileSync(LATEST, 'utf8')
      if (!latest.includes(`version: ${VERSION}`)) {
        fail('latest.yml 版本与 package.json 不一致')
      }
      if (!latest.includes(`path: local-resource-manager-${VERSION}-win-x64-setup.exe`)) {
        fail('latest.yml 未指向当前安装包')
      }
      if (!existsSync(BLOCKMAP)) {
        fail(
          `缺少差分更新 blockmap：${basename(BLOCKMAP)}（latest.yml 有 blockMapSize 时客户端增量更新会失败）`,
        )
      } else {
        ok(`差分更新 blockmap 存在（${(statSync(BLOCKMAP).size / 1024).toFixed(0)} KB）`)
      }
    }
    if (existsSync(APP_UPDATE)) {
      const conf = readFileSync(APP_UPDATE, 'utf8')
      if (!conf.includes('provider: github')) {
        fail('app-update.yml 未配置 GitHub provider')
      }
    }
    checkSignatures()
  }

  if (!existsSync(join(BACKEND_DIR, '_internal'))) {
    fail('缺少冻结后端 _internal 目录')
  }
  // 安装包冒烟只依赖 setup.exe，与包内后端内容无关 —— 放在 infra 检查之前跑，
  // 这样即使某个渠道没打进包，也仍然拿得到安装/卸载的真实行为证据。
  if (!BACKEND_ONLY && !SKIP_INSTALL_SMOKE) await smokeInstaller()

  if (!(await checkInfraInFrozen())) process.exit(1)
  if (!(await smokeFrozenBackend())) process.exit(1)
  if (failed) process.exit(1)

  if (BACKEND_ONLY) {
    console.log('\n[verify] PASS（backend-only）')
    return
  }

  const entries = await Promise.all(
    [SETUP, ZIP].map(async (path) => `${await sha256(path)}  ${basename(path)}`),
  )
  writeFileSync(SUMS, `${entries.join('\n')}\n`, 'utf8')
  console.log(`\n[verify] PASS → ${SUMS}\n${entries.join('\n')}`)
  if (warned) console.log('[verify] 有告警（见上），未影响退出码')
}

main().catch((error) => {
  fail(error instanceof Error ? error.message : String(error))
  process.exit(1)
})
