/**
 * 发布产物校验：产物存在/版本命名 → 冻结后端启动 + /health 冒烟 → SHA256SUMS。
 *
 * 2026-12-12（F7）补齐的检查：
 *   - infra 渠道：冻结后端必须 `--check-infra` 通过（infra/infracomic 两个渠道
 *     曾因 PyInstaller 未收集 infra 而在发布包里静默消失）
 *   - 差分更新：latest.yml 引用的安装包必须有 .blockmap
 *   - 签名：安装包/后端/exe 的 Authenticode 状态（默认告警，--require-signature 变硬门禁）
 *   - tag↔版本：tag/CI ref 与 apps/desktop/package.json version 必须一致
 *   - 安装冒烟：NSIS 静默安装到临时目录 → 装好的后端 --check-infra → 在临时隔离根
 *     真启动一次 Electron（SM_USER_DATA_DIR + --user-data-dir + 隔离 LOG_DIR/APPDATA；
 *     不读写真实 %APPDATA%/local-resource-manager/root.json 与真实数据根）→ 静默卸载
 *     → 校验无残留（防止"装完打不开"和"卸载留目录"这两类只在用户机器上暴露的问题）
 *
 * 用法：
 *   node scripts/verify-release.mjs                    # 全量（release/ 下产物 + 安装冒烟）
 *   node scripts/verify-release.mjs --backend-only     # 只校验冻结后端（冻结后本地快速跑）
 *   node scripts/verify-release.mjs --skip-install-smoke
 *   node scripts/verify-release.mjs --skip-launch-smoke
 *   node scripts/verify-release.mjs --require-signature  # CI 打开代码签名后启用
 *   node scripts/verify-release.mjs --help               # 只打印选项
 * 退出码 0=通过；非 0=失败。
 */
import { spawn, spawnSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import {
  createReadStream,
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  readdirSync,
  rmSync,
  statSync,
  writeFileSync,
} from 'node:fs'
import { createServer } from 'node:net'
import { homedir, tmpdir } from 'node:os'
import { basename, dirname, isAbsolute, join, relative, resolve, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const VERSION = JSON.parse(readFileSync(join(ROOT, 'apps/desktop/package.json'), 'utf8')).version
const args = process.argv.slice(2)
const has = (flag) => args.includes(`--${flag}`)
if (has('help') || args.includes('-h')) {
  console.log(
    [
      '用法: node scripts/verify-release.mjs [选项]',
      '',
      '选项:',
      '  --help                只打印本说明，不执行校验',
      '  --backend-only        只校验冻结后端（跳过安装包/asar/最新版元数据）',
      '  --skip-install-smoke  跳过 NSIS 安装/Electron 启动/卸载冒烟',
      '  --skip-launch-smoke   只做 NSIS 安装/卸载与后端 --check-infra，不启动 Electron',
      '  --require-signature   签名无效/缺失时判失败（默认只告警）',
      '',
      'Electron 启动冒烟始终在本次命令创建的临时隔离根内运行（userData/root.json/日志/DB），',
      '不读取也不写入真实 %APPDATA%/local-resource-manager 与真实数据根。',
    ].join('\n'),
  )
  process.exit(0)
}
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

/** 等隔离目录里出现非空文件（后端启动/迁移需要一点时间）。 */
async function waitForNonEmptyFile(path, timeoutMs) {
  const deadline = Date.now() + timeoutMs
  while (Date.now() < deadline) {
    try {
      if (existsSync(path) && statSync(path).size > 0) return true
    } catch {
      /* 还没写完，继续等 */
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

/**
 * 从 app-update.yml 文本取 publisherName 列表。
 * 与 apps/desktop 的 publisherNamesFromUpdateConfig 同义：electron-builder 会写成
 * 标量（`publisherName: CN=...`）或块列表（`publisherName:\n  - CN=...`），这里都认。
 */
function publisherNamesFromUpdateConfig(yaml) {
  const lines = yaml.split(/\r?\n/)
  const clean = (value) => {
    let text = value.trim()
    if (text.length >= 2) {
      const first = text[0]
      const last = text[text.length - 1]
      if ((first === '"' && last === '"') || (first === "'" && last === "'")) {
        text = text.slice(1, -1).replace(/''/g, "'").replace(/\\"/g, '"').trim()
      }
    }
    return text
  }
  const usable = (names) =>
    names.map(clean).filter((n) => n && n !== 'null' && n !== '~')
  for (let i = 0; i < lines.length; i++) {
    const match = /^publisherName\s*:\s*(.*)$/.exec(lines[i])
    if (!match) continue
    const inline = match[1].trim()
    if (!inline || inline === 'null' || inline === '~') {
      const names = []
      for (let next = i + 1; next < lines.length; next++) {
        if (!/^\s/.test(lines[next])) break
        const item = /^\s*-\s+(.*)$/.exec(lines[next])
        if (!item) break
        names.push(item[1])
      }
      return usable(names)
    }
    if (inline.startsWith('[')) {
      if (!inline.endsWith(']')) return []
      return usable(inline.slice(1, -1).split(','))
    }
    return usable([inline])
  }
  return []
}

/**
 * RFC 2253 子集解析，语义与 electron-updater 依赖的 builder-util-runtime
 * `parseDn` 相同：electron-updater 下载更新后就是按这个规则把 app-update.yml 的
 * publisherName 与 Get-AuthenticodeSignature 的 SignerCertificate.Subject 比较。
 * 复制一份（不新增依赖），让 --require-signature 的校验与真实更新校验同构。
 */
function parseDn(seq) {
  let quoted = false
  let key = null
  let token = ''
  let nextNonSpace = 0
  seq = seq.trim()
  const result = new Map()
  for (let i = 0; i <= seq.length; i++) {
    if (i === seq.length) {
      if (key !== null) result.set(key, token)
      break
    }
    const ch = seq[i]
    if (quoted) {
      if (ch === '"') {
        quoted = false
        continue
      }
    } else {
      if (ch === '"') {
        quoted = true
        continue
      }
      if (ch === '\\') {
        i++
        const ord = parseInt(seq.slice(i, i + 2), 16)
        if (Number.isNaN(ord)) {
          token += seq[i]
        } else {
          i++
          token += String.fromCharCode(ord)
        }
        continue
      }
      if (key === null && ch === '=') {
        key = token
        token = ''
        continue
      }
      if (ch === ',' || ch === ';' || ch === '+') {
        if (key !== null) result.set(key, token)
        key = null
        token = ''
        continue
      }
    }
    if (ch === ' ' && !quoted) {
      if (token.length === 0) continue
      if (i > nextNonSpace) {
        let j = i
        while (seq[j] === ' ') j++
        nextNonSpace = j
      }
      if (
        nextNonSpace >= seq.length ||
        seq[nextNonSpace] === ',' ||
        seq[nextNonSpace] === ';' ||
        (key === null && seq[nextNonSpace] === '=') ||
        (key !== null && seq[nextNonSpace] === '+')
      ) {
        i = nextNonSpace - 1
        continue
      }
    }
    token += ch
  }
  return result
}

/** 与 electron-updater 的 Windows 校验器同规则：CN 简写或完整 DN 的逐项比较。 */
function signerMatchesPublisher(publisherNames, subject) {
  const parsedSubject = parseDn(subject ?? '')
  return publisherNames.some((name) => {
    const dn = parseDn(name)
    if (dn.size) {
      return Array.from(dn.keys()).every((key) => dn.get(key) === parsedSubject.get(key))
    }
    return name === parsedSubject.get('CN')
  })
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
  let publisherNames = []
  try {
    publisherNames = publisherNamesFromUpdateConfig(readFileSync(APP_UPDATE, 'utf8'))
  } catch {
    // app-update.yml 缺失时上面已 fail
  }
  for (const row of rows) {
    if (row.status === 'Valid') {
      ok(`签名有效 ${basename(row.path)}（${row.signer ?? 'unknown'}）`)
      // 真正的更新校验对象是下载下来的 NSIS 安装包：它的签名主体必须命中 publisherName，
      // 否则签名就算 Valid，electron-updater 也会拒绝安装。
      if (
        basename(row.path) === basename(SETUP) &&
        publisherNames.length > 0 &&
        !signerMatchesPublisher(publisherNames, row.signer)
      ) {
        const message =
          `安装包签名主体与 app-update.yml publisherName 不一致（signer=${row.signer ?? 'unknown'}，` +
          `publisherName=${publisherNames.join(' | ')}）；安装版下载更新后会被 electron-updater 拒绝`
        if (REQUIRE_SIGNATURE) fail(message)
        else warn(message)
      }
    } else if (REQUIRE_SIGNATURE) {
      fail(`签名无效/缺失 ${basename(row.path)}：${row.status}`)
    } else {
      warn(`未签名 ${basename(row.path)}：${row.status}（开启 --require-signature 后为硬门禁）`)
    }
  }
}

/** NSIS 安装冒烟：静默装到临时目录 → 文件齐全 → 静默卸载 → 无残留。 */

function samePath(a, b) {
  const left = resolve(a)
  const right = resolve(b)
  return process.platform === 'win32' ? left.toLowerCase() === right.toLowerCase() : left === right
}

/** child 严格位于 parent 之下（规范化后比较）。 */
function isInside(parent, child) {
  const rel = relative(resolve(parent), resolve(child))
  if (!rel || rel === '..' || rel.startsWith(`..${sep}`) || isAbsolute(rel)) return false
  return true
}

/**
 * 安装版 Electron 的隔离根（每次冒烟一个 mkdtemp 目录，finally 中清理）。
 *
 * 0.4.4+ 的 main 在启动最早处支持 SM_USER_DATA_DIR（仅绝对路径）：先于 initAppRoot 与
 * 任何 userData 使用执行 app.setPath('userData', ...)，所以 root.json 查询、日志、
 * 后端默认 library.db / backups 全落在该目录。Electron 44（Windows）不认 APPDATA 且
 * 旧 main 会把 --user-data-dir 覆盖为真实 appData/local-resource-manager，故必须靠产品
 * 代码的 env 覆盖；--user-data-dir 同时指向隔离 userData，让 Chromium 的缓存也落此。
 * 真实 userData 只用于路径防呆比较，不读取也不写入其中任何文件（包括 root.json）。
 */
function createElectronIsolation() {
  const realAppDatas = [
    process.env.APPDATA,
    process.platform === 'win32' ? join(homedir(), 'AppData', 'Roaming') : null,
  ].filter(Boolean)
  const realUserDatas = realAppDatas.map((dir) => join(dir, 'local-resource-manager'))
  const baseDir = mkdtempSync(join(RELEASE, '.verify-isolation-'))
  const userDataDir = join(baseDir, 'user-data')
  const layout = {
    baseDir,
    userDataDir,
    logsDir: join(userDataDir, 'logs'),
    appDataDir: join(baseDir, 'roaming'),
    localAppDataDir: join(baseDir, 'local'),
  }
  try {
    // 防呆：隔离根与目标目录绝不能等于、包含或落在真实 userData/appData 中。
    for (const forbidden of [...realAppDatas, ...realUserDatas]) {
      if (
        samePath(baseDir, forbidden) ||
        isInside(baseDir, forbidden) ||
        isInside(forbidden, baseDir)
      ) {
        throw new Error(`隔离根 ${baseDir} 与真实目录 ${forbidden} 冲突，拒绝启动安装版`)
      }
    }
    for (const [name, dir] of Object.entries({
      userDataDir: layout.userDataDir,
      logsDir: layout.logsDir,
      appDataDir: layout.appDataDir,
      localAppDataDir: layout.localAppDataDir,
    })) {
      if (!isInside(baseDir, dir) || realUserDatas.some((real) => samePath(dir, real))) {
        throw new Error(`隔离目标 ${name}=${dir} 未落在隔离根内，拒绝启动安装版`)
      }
    }
    for (const dir of [
      layout.userDataDir,
      layout.logsDir,
      layout.appDataDir,
      layout.localAppDataDir,
    ]) {
      mkdirSync(dir, { recursive: true })
    }
  } catch (error) {
    rmSync(baseDir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 })
    throw error
  }

  console.log(`[verify] Electron 隔离根 ${layout.baseDir}`)
  console.log(
    `[verify]   SM_USER_DATA_DIR=${layout.userDataDir}（root.json 查询 / userData / logs / DB / backups）`,
  )
  console.log(`[verify]   --user-data-dir=${layout.userDataDir}`)
  console.log(
    `[verify]   子进程 APPDATA=${layout.appDataDir} LOCALAPPDATA=${layout.localAppDataDir} LOG_DIR=${layout.logsDir}`,
  )
  return layout
}

/** 只给 Electron 子进程：剥掉会把后端/渲染/日志重定向到别处的宿主环境变量。 */
function isolatedLaunchEnv(layout) {
  const env = { ...process.env }
  for (const key of Object.keys(env)) {
    if (key.startsWith('BACKEND_')) delete env[key]
    if (
      [
        'PROJECT_ROOT',
        'ELECTRON_RUN_AS_NODE',
        'ELECTRON_NO_ATTACH_CONSOLE',
        'ELECTRON_RENDERER_URL',
        'ELECTRON_LOG_FILE',
        'NODE_OPTIONS',
      ].includes(key)
    ) {
      delete env[key]
    }
  }
  env.SM_USER_DATA_DIR = layout.userDataDir
  env.APPDATA = layout.appDataDir
  env.LOCALAPPDATA = layout.localAppDataDir
  env.LOG_DIR = layout.logsDir
  return env
}

function cleanupElectronIsolation(layout) {
  try {
    rmSync(layout.baseDir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 })
  } catch (error) {
    warn(
      `隔离目录清理失败（可手动删除）：${layout.baseDir}：${error instanceof Error ? error.message : String(error)}`,
    )
  }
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

    // 旧安装版（0.4.4 隔离修复前）不认 SM_USER_DATA_DIR，main 会把 userData 强行设回真实
    // %APPDATA%/local-resource-manager。启动前必须静态确认安装包里的 main 带隔离支持，
    // 否则拒绝启动 GUI，避免校验本身再次读写真实数据根。
    const installedAsar = join(installDir, 'resources', 'app.asar')
    let supportsIsolation = false
    try {
      supportsIsolation =
        existsSync(installedAsar) && readFileSync(installedAsar).includes('SM_USER_DATA_DIR')
    } catch {
      supportsIsolation = false
    }
    if (!supportsIsolation) {
      fail('安装版 main 不支持 SM_USER_DATA_DIR 隔离（旧产物或未重建），拒绝启动 Electron GUI')
    }

    // 真启动一次 Electron：壳 + 随包后端 + 首次数据目录初始化（只允许落在本次隔离根）
    if (SKIP_LAUNCH_SMOKE) {
      warn('--skip-launch-smoke：跳过安装后的启动冒烟')
    } else if (!supportsIsolation) {
      warn('安装版缺少数据隔离支持，已跳过启动冒烟（不会落到真实 userData）')
    } else {
      const isolation = createElectronIsolation()
      let child = null
      try {
        const launchedAt = Date.now()
        // 宿主/CI 可能带着 ELECTRON_RUN_AS_NODE=1（本仓 agent 环境就有），或带 BACKEND_* /
        // LOG_DIR 调试变量把子进程指到别处；isolatedLaunchEnv 统一切到隔离根并剥掉这些值。
        const childEnv = isolatedLaunchEnv(isolation)
        child = spawn(appExe, [`--user-data-dir=${isolation.userDataDir}`], {
          stdio: 'ignore',
          windowsHide: true,
          env: childEnv,
        })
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
          // 隔离后单实例锁在临时 userData 内，真实安装版即使正在运行也不影响本次启动。
          fail('Electron 冒烟失败：安装后的主程序启动即退出')
        } else {
          // 日志在本轮启动之后被写过，才算真正跑起来（而不是空壳存活）；只看隔离日志目录。
          const logged = await waitForFreshLog([isolation.logsDir], launchedAt)
          if (logged) ok(`Electron 冒烟 OK（进程存活且写入日志 ${logged}）`)
          else warn(`Electron 进程存活，但 20 s 内没看到新日志（${isolation.logsDir}）`)

          const isolatedDb = join(isolation.userDataDir, 'library.db')
          if (await waitForNonEmptyFile(isolatedDb, 10_000)) {
            const backupsDir = join(isolation.userDataDir, 'backups')
            const backups = existsSync(backupsDir)
              ? readdirSync(backupsDir).filter((name) => name.startsWith('library-'))
              : []
            ok(
              `隔离数据根已初始化：DB ${isolatedDb}（${(statSync(isolatedDb).size / 1024).toFixed(0)} KB），` +
                `迁移备份 ${backups.length} 个${backups.length > 0 ? `（${backups.join(', ')}）` : ''}`,
            )
            let dbInLog = false
            try {
              for (const name of readdirSync(isolation.logsDir)) {
                const file = join(isolation.logsDir, name)
                if (statSync(file).isFile() && readFileSync(file, 'utf8').includes(isolatedDb)) {
                  dbInLog = true
                  break
                }
              }
            } catch {
              /* 日志还在写，不影响隔离 DB 文件本身的证据 */
            }
            if (dbInLog) ok(`隔离日志确认后端使用隔离 DB：${isolatedDb}`)
            else warn(`隔离日志暂未出现 DB 路径 ${isolatedDb}（以隔离目录内 DB 文件为准）`)
          } else {
            fail(
              `隔离数据根未在 10 s 内出现非空 library.db：${isolatedDb}（SM_USER_DATA_DIR 未生效或后端未启动）`,
            )
          }
        }
      } finally {
        if (child) killTree(child)
        cleanupElectronIsolation(isolation)
      }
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
      const publisherNames = publisherNamesFromUpdateConfig(conf)
      if (publisherNames.length > 0) {
        ok(`app-update.yml 带 publisherName（${publisherNames.join(' | ')}）`)
      } else if (REQUIRE_SIGNATURE) {
        fail('--require-signature：app-update.yml 缺 publisherName（安装版会 fail-closed 停用自动更新）')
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
