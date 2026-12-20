# 2026-12-19 · 签名链路实跑与生产证书接入

> 对应批 7 残留：「签名证书（要恢复自动更新必须有）」。
> 结论先行：**用本机临时自签证书跑通了 electron-builder 签名 → `app-update.yml` 出现 `publisherName` →
> 安装版日志不再 `auto-update disabled`**；**生产仍缺一张受信 CA 签发的真实证书**，本轮没有、也不能
> 伪造正式签名。自签证书只用于验证流水线，**不能分发**。全程未提交，PFX/密码/测试二进制均已清理。

## 1. 结论与证据一览

| 项 | 结果 |
|------|------|
| 自签证书 | `Cert:\CurrentUser\My`，`CN=Source Manager Dev Test Signing (not for release)`，RSA 3072 / SHA-256，2 天有效；**未**导入 Root（`CurrentUser\Root`、`LocalMachine\Root` 均无此 Subject） |
| 签名打包 | `electron-builder 26.15.3` + `electron-updater 6.8.9`，`EXIT=0`，277.9 s；输出独立 ASCII 目录 `D:\Project\.lrm-release-signed-test`（已删，`release/` 未覆盖、hash 不变） |
| 签名产物 | 安装包 setup / 主程序 exe / 后端 exe / ffprobe / elevate **全部带签名**；`Get-AuthenticodeSignature` = `UnknownError`（自签根不受信，**不是** `NotSigned`），signer = 上述 CN，thumbprint `C3DFCC5A415787DBC2012E32BCE48401AA521C63` |
| `app-update.yml` | 自动多出 `publisherName` 块列表，值 = 证书 Subject 的 CN；见 §3.3 |
| 安装版日志 | 隔离启动后 `19:22:11 ... Checking for update`，**没有** `[update] auto-update disabled`；同一台机器的未签名基线（`release/` 0.4.4，19:02:03）有 disabled |
| 安装/卸载 | NSIS 静默安装 exit 0（27.8 s）→ 启动（存活、写日志、临时 DB 999,424 B）→ 杀进程 → 静默卸载 exit 0 → 安装目录被删 |
| 能否分发 | **否**。自签不被 Windows 信任链 / SmartScreen 信任；electron-updater 下载后校验要求 `Status=Valid`，自签的 `UnknownError` 会被拒。只证明构建与启动链路 |
| 生产还差 | 受信 CA 签发的代码签名证书（OV/EV 或云签名方案）→ 配 GitHub secrets → 用真实证书重跑一次签名/安装/更新验证。这次未购买、未签真实包、未实跑真实更新换版 |

## 2. 机制事实（读本仓安装的 26.15.3 / 6.8.9 源码，不是猜）

源码位置（pnpm 布局）：

- `node_modules/.pnpm/app-builder-lib@26.15.3_*/node_modules/app-builder-lib/out/codeSign/windowsSignToolManager.js`
- `.../app-builder-lib/out/publish/PublishManager.js`、`out/winPackager.js`、`out/platformPackager.js`
- `node_modules/.pnpm/electron-updater@6.8.9_*/node_modules/electron-updater/out/windowsExecutableCodeSignatureVerifier.js`

1. **环境变量**：Windows 签名器先看 `WIN_CSC_LINK`，没有再回退 `CSC_LINK`；密码先看
   `WIN_CSC_KEY_PASSWORD`，再回退 `CSC_KEY_PASSWORD`（另有 `signtoolOptions.certificatePassword` 等更高优先项）。
   值可为 `https://` URL、PFX 的 base64 或本机文件路径。空串 = 没有签名信息 = 跳过签名。
2. **`publisherName` 自动写入**：`WindowsSignToolManager.computedPublisherName` 优先取
   `win.signtoolOptions.publisherName`（字符串或数组）；没设则取 **PFX 中代码签名证书 Subject 的 CN**
   （`certInfo.commonName`，单元素数组）。`PublishManager.getAppUpdatePublishConfiguration` 在
   Windows 且 `win.verifyUpdateCodeSignature !== false` 时把该值塞进 `app-update.yml` 的 `publisherName`；
   没有证书则为 `null` → 字段省略 → 安装版 fail-closed。**不需要**手写 `signtoolOptions.publisherName`；
   只有想钉完整 DN（而不是 CN 简写）或覆盖默认值时才设。实际产物是 YAML 块列表（见 §3.3）。
3. **`win.verifyUpdateCodeSignature`**：electron-builder 26 里它只决定「builder 是否计算并写入
   `publisherName`」（`WinPackager.isForceCodeSigningVerification`），**不是**下载后的校验实现本身。
   下载后校验是 electron-updater 的 `verifySignature`：跑 `Get-AuthenticodeSignature`，要求
   `Status === 0`（`Valid`）并按 `parseDn` 规则比较 `SignerCertificate.Subject` 与 `publisherName`
   （CN 简写只比 CN，并会 warn `Please add your full Distinguished Name (DN)`）。所以本仓保留
   `verifyUpdateCodeSignature: true` 表达意图，同时 `update.ts` 仍需在无 `publisherName` 时自己 fail-closed。
4. **`forceCodeSigning`**：默认 false。`WinPackager._sign` 只在 `forceCodeSigning === true` 且
   `signWindows` 返回 false 时抛错；不强制时缺/错凭据可能只留 warning 然后出无签名包。
   本仓默认保持 false（本地无证书也要能出包，更新保持停用）；CI 在配了证书时由 `release.mjs` 追加
   `--config.forceCodeSigning=true`，并以 `verify-release --require-signature` 做硬门禁。
5. **自签为什么不能算通过**：electron-updater 只在 `data.Status === 0`（Valid）时做主体匹配。
   自签根不在信任链里 → `UnknownError`（本机实测文案：
   `A certificate chain processed, but terminated in a root certificate which is not trusted by the trust provider`）
   → 下载更新后会被拒。自签只覆盖「证书 → 签名 → publisherName → 安装版不 disabled」的构建链路。

## 3. 本机自签实跑

### 3.1 临时证书

```powershell
$work = Join-Path $env:TEMP 'lrm-signing-20261219-191150'
$cert = New-SelfSignedCertificate -Type CodeSigningCert `
  -Subject 'CN=Source Manager Dev Test Signing (not for release)' `
  -FriendlyName 'Source Manager Dev Test Signing (not for release)' `
  -CertStoreLocation 'Cert:\CurrentUser\My' `
  -KeyAlgorithm RSA -KeyLength 3072 -HashAlgorithm SHA256 `
  -NotAfter (Get-Date).AddDays(2) -KeyExportPolicy Exportable
# 随机 24 字节 base64 作临时密码 → ConvertTo-SecureString → Export-PfxCertificate 到 $work\dev-test-signing.pfx
```

- 只在 `Cert:\CurrentUser\My`（有私钥、可导出）；**没有**安装到任何 Root / Trusted Publisher。
- Subject CN 带 `(not for release)`，不会与未来真实证书的 CN 冲突。
- PFX：`C:\Users\cwt\AppData\Local\Temp\lrm-signing-20261219-191150\dev-test-signing.pfx`（3,630 B），
  随机密码只写在同一临时目录的 `password.txt`；两者与目录均已删除。
- 有效期：`NotBefore=2026-12-19 19:01:51`，`NotAfter=2026-12-21 19:11:50`，thumbprint 见 §1。

### 3.2 打包命令与结果

```powershell
Set-Location 'D:\Project\资源管理器\apps\desktop'
$env:CSC_LINK = "$work\dev-test-signing.pfx"
$env:CSC_KEY_PASSWORD = (Get-Content "$work\password.txt" -Raw).Trim()
$env:ELECTRON_BUILDER_OFFLINE = 'true'   # 仅本地：跳过时间戳，避免测试依赖网络
pnpm exec electron-builder --win --x64 --publish never `
  --config.directories.output=D:/Project/.lrm-release-signed-test `
  --config.forceCodeSigning=true
```

- `EXIT=0 ELAPSED=277.9s`。复用现有 `apps/desktop/out`、`apps/backend/dist`；输出到同盘 ASCII 目录
  （仓库路径含中文，NSIS 临时安装对非 ASCII 输出目录会失败；`release.mjs` 用同样的 stage 方案）。
- 日志依次出现 `signing with signtool.exe` / `signing file=... certificateFile=...<临时 PFX>`：
  `resources/backend/source-manager-backend.exe`、`resources/ffprobe/ffprobe.exe`、
  `local-resource-manager.exe`、`resources/elevate.exe`、`...setup.__uninstaller.exe`、`...setup.exe`，
  最后 `building block map`。
- 产物（stage，已删除）：

| 文件 | 字节 | 备注 |
|------|------:|------|
| `local-resource-manager-0.4.4-win-x64-setup.exe` | 272,244,688 | SHA-256 `337a92d7b4a0a91f1c36d605d2cd249a988ceb8a902f10d96efff903c69b21fc` |
| `...setup.exe.blockmap` | 285,168 | |
| `local-resource-manager-0.4.4-win-x64.zip` | 353,696,157 | 绿色包不参与自动更新 |
| `latest.yml` | 389 | version 0.4.4；`size: 272244688` 与 setup 一致；sha512 与重算一致 |

- `Get-AuthenticodeSignature` 结果（5 个 exe 同证书；`TimeStamperCertificate` 为 null，因为本地
  `ELECTRON_BUILDER_OFFLINE=true`；CI 不要设它，让 electron-builder 走默认 RFC3161 时间戳）：

| 文件 | Status | Signer Subject |
|------|--------|----------------|
| setup.exe | UnknownError | `CN=Source Manager Dev Test Signing (not for release)` |
| `win-unpacked/local-resource-manager.exe` | UnknownError | 同上 |
| `win-unpacked/resources/backend/source-manager-backend.exe` | UnknownError | 同上 |
| `win-unpacked/resources/ffprobe/ffprobe.exe` | UnknownError | 同上 |
| `win-unpacked/resources/elevate.exe` | UnknownError | 同上 |

### 3.3 签名后 `app-update.yml`（stage 的 `win-unpacked/resources/app-update.yml`，SHA-256 `db2b6fda…17d1`）

```yaml
owner: MyLoveou
repo: local-resource-manager
provider: github
updaterCacheDirName: desktop-updater
publisherName:
  - Source Manager Dev Test Signing (not for release)
```

对照未签名 `release/win-unpacked/resources/app-update.yml`：只有前四行，无 `publisherName`。

### 3.4 安装版启动日志（隔离）

为了不碰真实数据：安装到临时目录；启动前把 `%APPDATA%\local-resource-manager\root.json`
临时改指向一个临时统一根（预置 0 字节 `library.db`，后端在其中正常迁移），原文件按原字节备份、
`finally` 还原（还原后 SHA-256 仍为 `b42f8c733de08c418ca91b8b6e72b66c558293d37b673f7ee9e31148d34b344f`，
与改前相同）。真实 `D:\Data\SourceManager` 的日志 mtime 仍是 19:02:04（未被本次写入）。
该临时根已删除。

隔离根里的 `main-2026-12-19.log` 关键行（原文）：

```text
19:22:00 - [main] - INFO - [main] log dir C:\Users\cwt\AppData\Local\Temp\lrm-signed2-N2sYFv\root\logs
19:22:00 - [main] - INFO - [main] data root C:\Users\cwt\AppData\Local\Temp\lrm-signed2-N2sYFv\root
19:22:00 - [main] - INFO - [main] starting backend…
19:22:03 - [main] - INFO - [main] backend ready http://127.0.0.1:64494
19:22:03 - [renderer] - INFO - [renderer] navigating to /
19:22:11 - [main] - INFO - Checking for update
19:22:11 - [main] - INFO - Generated new staging user ID: c6eec818-ca11-5800-bb9c-087c6aac54a5
```

- **没有** `[update] auto-update disabled ...`；`initUpdater` 的 fail-closed 分支已通过，
  8 s 后 `checkForUpdates()` 真的走到了 `autoUpdater.checkForUpdates()`（`Checking for update`）。
- 对照：未签名 `release/` 的基线（`D:\Data\SourceManager\logs\main-2026-12-19.log` 19:02:03）有
  `[update] auto-update disabled 当前安装未配置更新签名发布者，已停用自动更新，请从发布页手动下载新版本`。
- 看到 `Checking for update` 后即结束等待并杀进程，**没有等网络返回**，所以「检查结果/下载更新」未验证。
- 静默安装 exit 0（27.8 s）→ 后端就绪、临时 `library.db` 999,424 B → `taskkill /T /F` →
  卸载器 `/S` exit 0 → 主程序被移除 → 安装目录 / 临时根均不存在；无 `local-resource-manager` 进程残留。
- 用自签包跑 `verify-release --require-signature` 按设计**会失败**（Status=UnknownError），不要当通过。

## 4. 仓库 / CI 接入（生产证书就绪后即可直接用）

### 4.1 CI（`.github/workflows/release-windows.yml` 的 `Release` step）

| GitHub secret | 映射到 step env | 说明 |
|---------------|-----------------|------|
| `WINDOWS_CSC_LINK` | `CSC_LINK` 和 `WIN_CSC_LINK` | PFX 的 base64（推荐）或 runner 可读的 https URL/路径 |
| `WINDOWS_CSC_KEY_PASSWORD` | `CSC_KEY_PASSWORD` 和 `WIN_CSC_KEY_PASSWORD` | PFX 密码 |

- 未配置 secrets：变量为空串 → electron-builder 视为不签名 → 无 `publisherName` → 安装版仍 fail-closed；
  `RELEASE_REQUIRE_SIGNATURE` 表达式为 `'0'`，`release.mjs` 行为与改动前一致（无证书路径不被改坏）。
- 配置了 `WINDOWS_CSC_LINK`：`RELEASE_REQUIRE_SIGNATURE='1'` → `release.mjs`
  1. 在清理旧产物前校验 `WIN_CSC_LINK/CSC_LINK` 与 `WIN_CSC_KEY_PASSWORD/CSC_KEY_PASSWORD` 非空（缺则早退）；
  2. 给 electron-builder 追加 `--config.forceCodeSigning=true`（签不上就失败，而不是悄悄出无签名包）；
  3. 最后跑 `node scripts/verify-release.mjs --require-signature` 硬门禁，失败则不进入上传/发布步骤。

### 4.2 `scripts/verify-release.mjs`

`--require-signature` 现在检查（默认不加该 flag 时保持原行为：只告警）：

- setup / 主程序 / 后端 exe 的 Authenticode 必须 `Valid`（原有）；
- `app-update.yml` 必须带非空 `publisherName`（新增；缺失即 fail）；
- setup 签名主体必须命中 `publisherName`（新增；比较规则与 electron-updater 一致：复制了
  builder-util-runtime 的 `parseDn` 语义，支持 CN 简写或完整 DN 的逐项比较；否则即使签名 Valid，
  下载后也会被 electron-updater 拒装）；
- 若 `Valid` 但主体不匹配：`--require-signature` 下 fail，否则 warn。

验证命令：

```powershell
node scripts/verify-release.mjs --help
node scripts/verify-release.mjs --require-signature      # 真实证书路径的硬门禁
node scripts/verify-release.mjs                          # 不带 flag：签名问题只告警（默认不强制）
```

（`release/` 里当前还是未签名 0.4.4；对它跑 `--require-signature` 应失败——尚未重出正式包。）

### 4.3 `apps/desktop/electron-builder.yml`（仅注释）

`win.verifyUpdateCodeSignature: true` 保留；补充说明它只控制 publisherName 是否写入、真正校验在
electron-updater；注明默认 publisherName = 证书 CN、`signtoolOptions.publisherName` 何时才需要设、
`forceCodeSigning` 为何默认不开。**配置行为未变**（没写死任何 publisherName / DN）。

## 5. 生产真实证书接入 runbook

### 5.1 买/取得证书

- 需要一张 **公开受信 CA 签发的 code signing 证书**（OV 或 EV；`Code Signing` EKU），签发给
  实际发布主体（公司/个人法定名）。关键词：DigiCert、Sectigo、GlobalSign、SSL.com 等；
  OV/EV 都可用于 Authenticode，EV 的历史 SmartScreen 优待并非恒定，声誉仍需积累。
- CA/B Forum 现行规则要求代码签名私钥放在硬件/云 HSM 里。很多 CA 不再提供可随意导出的 PFX，
  而给 USB token / 云签名客户端。**本 workflow 的 `CSC_LINK` 接线只适用于能拿到带私钥 PFX 的方案**
  （自建/受管 HSM 导出的 PFX，或 CA 允许 CI 导出）。若最终选的是：
  - **Azure Trusted Signing**：electron-builder 支持 `win.azureSignOptions`（或自定义
    `win.signtoolOptions.sign`），**当前 workflow 没有接**，需另加凭据/secrets 与配置，不属于本轮
    `WINDOWS_CSC_LINK` 路径；publisherName 的生成/校验规则仍需按 §2 验证。
  - 云 HSM 客户端签名（SSL.com eSigner、DigiCert KeyLocker 等）：同样需要另加签名步骤/自定义 sign 钩子。
- 证书要求建议：RSA ≥ 3072（或 ECDSA P-256）、SHA-256、有效期覆盖发版窗口；妥善保管私钥。
- **Subject 约定**：electron-builder 默认把证书 Subject 的 **CN** 写进 `publisherName`；
  electron-updater 用 CN 匹配 Subject 的 CN（会 warn 建议完整 DN）。即默认情况下「证书 Subject 的 CN」
  必须就是期望的发布者名。想钉完整 DN（更严格）：证书到手后在本仓 `apps/desktop/electron-builder.yml`
  的 `win.signtoolOptions.publisherName` 写入**与证书 Subject 完全一致的完整 DN**（或数组），
  否则下载更新会被 electron-updater 拒绝。**本轮没有写死任何 DN**（等真实证书再定）。
- 自签测试用的 CN 已带 `(not for release)`，不要把它写进生产配置。

### 5.2 存 secrets（不入库）

```powershell
# 1) 把 PFX 转成单行 base64（或使用 CA 提供的 https 链接）
[Convert]::ToBase64String([IO.File]::ReadAllBytes('C:\secure\codesign.pfx')) |
  Set-Content -NoNewline 'C:\secure\codesign.pfx.b64'
# 2) 写入 GitHub secrets（示例；也可在仓库 Settings → Secrets and variables → Actions 里手填）
gh secret set WINDOWS_CSC_LINK          < C:\secure\codesign.pfx.b64
gh secret set WINDOWS_CSC_KEY_PASSWORD  < C:\secure\password.txt
```

- 名称：`WINDOWS_CSC_LINK`、`WINDOWS_CSC_KEY_PASSWORD`。
- PFX/密码/证书绝不提交进仓库（也不要放进 `release/` 或 buildResources）；本机验证用完即删。

### 5.3 触发与验收

1. 改 `apps/desktop/package.json` 版本并打 tag `vX.Y.Z`（或手动 `workflow_dispatch` 试跑）→
   `Release Windows` workflow 的 `Release` step 自动签名。
2. 看 Actions 日志应出现 `signing file=... certificateFile=...`、`app-update.yml 带 publisherName`、
   `签名有效 ...`；`RELEASE_REQUIRE_SIGNATURE=1` 时任何签名/主体不匹配都会红并阻止上传。
3. 下载 setup 复核：

```powershell
Get-AuthenticodeSignature .\local-resource-manager-X.Y.Z-win-x64-setup.exe |
  Format-List Status,StatusMessage,@{n='Subject';e={$_.SignerCertificate.Subject}},TimeStamperCertificate
# 期望 Status: Valid、Subject 与 app-update.yml publisherName（CN 或完整 DN）一致、有 RFC3161 时间戳
Expand-Archive ... # 或安装后看 resources/app-update.yml
Get-Content .\resources\app-update.yml   # 必含与证书一致的 publisherName
```

4. 安装后查 `main-*.log`：不应再有 `[update] auto-update disabled`，应出现 `Checking for update`。
   真正的 check → download → electron-updater 校验 → 重启安装 仍需在真实 Release 上实跑一次。
5. 本地可先 `pnpm release:win`（同一 scripts 路径），然后 `node scripts/verify-release.mjs --require-signature`。

### 5.4 轮换 / 回退

- 换证书（续期/改名/换 CA）后，旧包的 `publisherName` 若不同，旧版将拒绝新证书签名的更新；
  要么保持 Subject 不变，要么评估跨版本过渡（electron-updater 也支持 publisherName 数组）。
- 临时退回未签名：清空/移除 secrets 即可 → 自动签名不执行、`RELEASE_REQUIRE_SIGNATURE=0` →
  安装版更新回到 fail-closed（手动下载），**不会** fail-open。

## 6. 本轮没做 / 残余风险

- 没有真实 CA 证书，也没有正式签名包；没有实跑「真实签名包的下载更新 → 校验 → 重启安装」。
- GitHub Actions 上的 workflow 未实跑（本机只跑了等价的 electron-builder 命令）；本机网络/缓存差异未覆盖。
- Azure Trusted Signing / 云 HSM 签名未接入；当前只支持 PFX（`CSC_LINK`）。
- SmartScreen 声誉、杀软放行无法本地验证。
- 自签证书在 Windows 上仍是 `UnknownError`（不受信）——按要求未安装到 Trusted Root；若跑到
  `--require-signature` 上按设计失败。临时证书只存在数分钟即删。
- 真实证书的 Subject/CN 确定后，若要钉完整 DN，需要在 `electron-builder.yml` 补 `signtoolOptions.publisherName`。

## 7. 清理确认

| 对象 | 结果 |
|------|------|
| 自签 PFX / 密码 / 构建日志 | `%TEMP%\lrm-signing-20261219-191150\` 整个目录已删（`WORK_EXISTS=False`） |
| 临时证书 | 已从 `Cert:\CurrentUser\My` 删除；`CurrentUser\Root` / `LocalMachine\Root` 自始至终无此证书 |
| 签名输出 stage | `D:\Project\.lrm-release-signed-test` 已删（`STAGE_EXISTS=False`） |
| 安装目录 / 隔离根 | 冒烟脚本 finally 已删，`exists=False`；无 `local-resource-manager` 进程 |
| `root.json` | 已按原字节还原，SHA-256 `b42f8c733de08c418ca91b8b6e72b66c558293d37b673f7ee9e31148d34b344f` |
| 正式未签名 `release/` | setup SHA-256 仍 `d5724125f0171f26559996e1948c458a1ee02401954463a6579ad4bb980def64`；app-update.yml 仍 `f79668f4…c397e`（未覆盖） |
| 仓库证书文件 | 无；未提交 |

## 8. changedPaths（本任务）

- `.github/workflows/release-windows.yml` — secrets→env、`RELEASE_REQUIRE_SIGNATURE`（仅配置证书时启用门禁）
- `scripts/release.mjs` — 签名硬门禁路径：env 早校验、`--config.forceCodeSigning=true`、`--require-signature`
- `scripts/verify-release.mjs` — `--require-signature` 增补 publisherName 存在性 + setup 签名主体匹配
- `apps/desktop/electron-builder.yml` — 仅注释（说明 verifyUpdateCodeSignature/publisherName/forceCodeSigning）
- `docs/requirements/features/app-update/设计.md` — 签名接入事实与门禁
- `docs/reviews/2026-12-19-signing-pipeline.md` — 本报告（新增）
