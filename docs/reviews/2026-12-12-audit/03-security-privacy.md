# 安全与隐私审查

- 审查对象：`D:\Project\资源管理器`（Electron 桌面壳 + 本机 FastAPI 后端 + 本地 SQLite/文件库）
- 审查方式：只读静态分析 + 定向只读命令（grep / 读文件）。未启动服务、未发外部请求、未改动源码。
- 审查时间：2026-12-12
- 审查人：security-auditor（member: t3 / attempt ce9e26a7）

## 1. 威胁模型

应用形态决定威胁模型：**本机单用户 Windows 桌面应用**，无远程服务端、无多租户、无跨用户数据。后端仅监听 `127.0.0.1`，由桌面端 spawn，端口随机、每启动生成随机 token。

**在范围内的攻击者/攻击面**

| 编号 | 攻击者能力 | 说明 |
| --- | --- | --- |
| A1 | 同一 Windows 用户下的其它进程/脚本 | 可读文件、读进程命令行与环境变量（WMI/`Get-CimInstance Win32_Process`）、可连 `127.0.0.1` 任意端口 |
| A2 | 用户被诱导打开的本机恶意程序/脚本 | 同上 |
| B1 | 被诱导打开的网页（任意浏览器） | 可发跨源请求；`Origin: null` 的 sandbox iframe 可读 CORS 允许的响应 |
| C1 | 恶意媒体文件 / 压缩包 / 电子书 / 漫画 | 导入或预览时触发：解析器缺陷、路径穿越、解压炸弹、命令注入 |
| D1 | 上游站点返回的恶意内容 | 刮削 HTML/JSON/封面/图标 |
| D2 | 网络中间人 | 后端 ↔ 外部站点（公共 Wi-Fi） |
| E1 | 被诱导导入的恶意设置/备份文件 | 设置导出是可分享的 `.json` |

**不在信任边界内（明确排除）**

- 已获得用户级代码执行的攻击者：此时本机文件、隐私库文件、进程与环境变量均可读，任何"本机密钥"方案都无法防护。
- 隐私密码**不是**针对 A1 的密码学边界。渲染进程手里有后端 token（见 L-1），任何驱动渲染进程的手段都能直接调 API。隐私密码的真实语义是"防临时借用电脑的人用 UI 看到内容"，这一点必须在文档里写清楚，避免被当成安全存储宣传。
- 不做真实攻击验证：未对任何外部站点发起请求，未做端口扫描/暴力破解实测。

## 2. 发现

> 级别口径：**High** = 在正常使用路径上就能把"内容层问题"升级为本机代码执行/数据损坏；**Medium** = 需要一次额外前提（导入文件、本机进程、特定配置）且后果实质；**Low** = 本机单用户威胁模型下影响有限，或属纵深防御/加固建议。
> 每条给「前提 → 影响 → 修复」，并附置信度（全部为静态代码证据，置信度按"代码事实 vs 可利用性"分别标注）。

### Blocker

无。未发现可被远程网页/媒体文件在默认配置下直接利用的远程代码执行或鉴权绕过。

### High

#### H-1 渲染进程拥有"任意本机程序执行 + 任意文件交给系统打开"的能力（IPC 面过大）

- **证据**
  - `apps/desktop/src/preload/index.ts:114-118` 暴露 `runCommand({template, path})`；`:106-109` `openAny`；`:98-101` `openPath`。
  - `apps/desktop/src/main/infrastructure/shellOpen.ts:177-226`：`shell:runCommand` 直接用渲染进程传入的 `template` 拆词，`spawn(exe, tokens.slice(1), {detached})`，**exe 完全由渲染进程决定，无白名单**（好在是参数数组、无 `shell=True`/拼接，因此无 shell 注入）。
  - `apps/desktop/src/main/infrastructure/shellOpen.ts` 的 `resolveExistingTarget`（见 `existingFile.ts`）只校验"路径存在且为文件/目录"，**不限制在资源库根目录内** → `openPath`/`openAny` 可让系统默认程序打开任意路径（含 `.exe/.lnk/.bat/.ps1`）。
  - 命令模板的真实来源是**可持久化、可导入的设置**：`apps/backend/app/settings/application/schemas.py:51-53` `ChannelSetting{ mode, command }`；`apps/backend/app/settings/application/transfer.py:120-145` 设置导入会写入 `channels`；渲染端 `apps/desktop/src/renderer/src/infrastructure/consume/consumeResource.ts:111-133` 读取该模板并调用 `runCommand`（要求模板含 `{path}`）。
- **攻击前提**：① 渲染进程代码执行（XSS、被投毒的渲染依赖、用户开启 `ELECTRON_DEVTOOLS=1` 后被诱导粘贴代码）；或 ② 用户导入一份恶意设置 JSON 并在该渠道上"用外部程序打开"某个文件（一次性点击）。
- **影响**：从"页面内容问题"直接升级为**当前用户权限的任意代码执行**，CSP、contextIsolation、窗口/导航拦截等所有纵深防护在此一步失效；`openAny` 还能把任意 `.exe/.lnk` 当成"打开文件"执行。
- **修复**：`runCommand` 改为只接受**命令 ID**，真实命令行在主进程侧由白名单/用户显式确认的映射得到；`openPath/openAny` 限制在资源库根或用户当场通过系统对话框选择的路径内，并拒绝可执行扩展名（`.exe/.com/.bat/.cmd/.ps1/.lnk/.scr/.msi`）；所有 `ipcMain.handle` 校验 `event.senderFrame.url` 是否为本应用页面；设置导入不得携带 `command` 字段（或导入后强制二次确认）。
- **置信度**：代码事实=高；当前可利用性=低（渲染端无 `v-html`/`innerHTML`，CSP 无 `unsafe-inline` 脚本，见第 3 节）。定级 High 是因为它把"未来任何一个渲染层缺陷"都放大成本机 RCE，而不是因为它现在就能被单独利用。

### Medium

#### M-1 隐私库过滤不一致：锁定态仍能从健康检查、`/content`、批量/回收站接口触达隐私资源

- **证据**
  - `apps/backend/app/library/api/health_deep.py:92-133` `GET /library/health/duplicates` 直接 `select(ResourceRow.title/type)` + `group by`，**未调用 `apply_privacy`** → 锁定态可读到隐私资源的标题与数量。
  - `apps/backend/app/library/api/health_deep.py:51-88` `POST /library/health/reprocess` 同样无隐私过滤，会遍历并**写**隐私资源文件的元数据（锁定态下可触发，对隐私资源产生副作用）。
  - `apps/backend/app/library/api/resources.py:169-179` `GET /library/{resource_id}/content` 与 `:182-193` `/{resource_id}/files/{file_id}/content` 只调 `get_file_by_role` / `get_file`，而这两个仓储方法（`apps/backend/app/library/infrastructure/repositories_resources.py:977-983` 等）**没有 private 判定** → 锁定态下知道 id 即可取到隐私资源的原始文件字节；详情接口 `get()` 有门（`repositories_resources.py:368-374`），内容接口漏了。
  - 对照：列表/搜索/统计/作者/合集等主入口均已统一走 `apply_privacy`（`apps/backend/app/library/infrastructure/resource_query.py:37-44`，使用点含 `repositories_resources.py:966,1064,1086,1113,1137,1179`、`repositories_collections.py:219`、`workbench.py:191,227,232`、`authors.py:63,91`、`health.py:191,203,224,259`、`persons.py:82`、`photo_bursts.py:123`、`ai/application/search.py`），`list_resources` 的 `private=true` 分支也显式 `require_unlocked`（`library/api/resources.py:106-111`）。
- **攻击前提**：库处于锁定态，且调用方持有后端 token（渲染进程恒持有，见 L-1）；id 连续可枚举。
- **影响**：隐私锁被绕过——锁定态仍可枚举隐私资源、读原始文件/缩略图、在"重复标题"页看到隐私标题。对"临时借用电脑的人"这一真实威胁，破坏力等同于没有锁。
- **修复**：把 private 校验下沉到仓储层（`get_file_by_role`/`get_file`/`get`/`batch`/`trash` 统一判断），或在所有资源端点加 `Depends(require_unlocked_if_private)`；`health/reprocess`、`health/duplicates` 加 `apply_privacy`；补一条"未解锁时 /content 对 private 资源返回 403/404"的回归测试。
- **置信度**：代码事实=高；实际泄露面=高（三条路径均可达）。

#### M-2 隐私库解锁无失败限速 + 弱密码下限，本机进程可离线/在线爆破

- **证据**：`apps/backend/app/library/application/privacy.py:89-98` `unlock()` 仅做一次 `_matches`，失败直接 403，**无失败计数、无退避、无锁定**；`:26` `MIN_PASSWORD_LENGTH = 6`；`:33` scrypt N=16384,r=8,p=1（单次约几十毫秒）；路由 `apps/backend/app/library/api/privacy.py:39` `POST /library/privacy/unlock`。
- **攻击前提**：A1（同用户进程）——读 Electron 进程命令行拿到 token（L-1），然后循环调用解锁接口。
- **影响**：6 位纯数字口令在 ~40ms/次下几分钟内可穷举；即便密码较长，也可以无限次在线猜测而不被记录。
- **修复**：按"全局累计失败"做指数退避（如 5 次后 30s、10 次后 5min、20 次锁定需重启），失败也写入操作日志；密码最短 8 位并要求字母+数字（或至少拒绝纯数字/常见口令）；比较值已用 `hmac.compare_digest`（`privacy.py`），这点保持不变。
- **置信度**：高（代码事实与后果都直接）。

#### M-3 可配置基址绕过 SSRF 校验：`mikan` base URL 未经 `validate_http_url`，设置导入即可让后端请求任意内网地址

- **证据**：`apps/backend/app/scrape/application/providers/mikan.py:124,140` 直接 `f"{base}/Home/Search"` / `f"{base}/Home/Bangumi/{id}"`，`base` 来自 `mikan_base_url()`（`apps/backend/app/settings/application/secrets.py:60-67`，可被 settings KV 或 env `MIKAN_BASE_URL` 覆盖），**全程无 `app.shared.utils.ssrf.validate_http_url`**；写入面是 `apps/backend/app/settings/application/service.py`（`patch_scrape`）与 `transfer.py:137-140`（设置导入）。
- **攻击前提**：E1——用户被诱导导入一份 `.json` 设置文件（或粘贴一个"镜像地址"），其中 `secrets.mikan = "http://127.0.0.1:<port>"` / 内网地址。
- **影响**：后端对任意 `http://` 内网/回环地址发起 GET（`follow_redirects=True`，20s 超时），可用来探测本机/内网服务并让目标服务产生副作用；响应文本会被解析后部分回显到 UI。对比：图片抓取路径（`scrape/application/images.py`）有域名白名单 + 手动重定向 + 私网校验，此处是同一个 SSRF 面上**未加固的旁路**。
- **修复**：所有可配置基址（mikan、未来 provider 自定义地址、`network.proxy_url`）在保存与使用前统一走 `validate_http_url`，且默认拒绝私网/回环（若确实需要自建镜像，用显式"允许私网地址"开关 + 二次确认）；`mikan` 请求同样改为手动跟随重定向并对每一跳复验。
- **置信度**：代码事实=高；可利用性=中（需要一个导入动作；导入本身是官方功能）。

#### M-4 自动更新的来源/签名加固未落地（依赖 electron-updater 默认行为 + 可被环境变量改向）

- **证据**：`apps/desktop/src/main/infrastructure/services/update.ts:40-45` 安装版判定；`:181-198` `autoUpdater` 配置：`autoDownload=false`、`autoInstallOnAppQuit=true`、`allowDowngrade=false`，并支持 `process.env.UPDATE_FEED_URL` 覆盖为 `generic` provider；全文件**未见** `verifyUpdateCodeSignature`/`publisherName` 显式配置；`apps/desktop/electron-builder.yml` 仅 11 行 `publish:` 段，未读到 `publisherName`/`certificateSubjectName`。
- **攻击前提**：D2（中间人）能改向更新源，或攻击者能设置 `UPDATE_FEED_URL`（A1 已可执行任意程序，故此项主要针对"误配置/内部镜像"场景）。
- **影响**：若发布端未配置签名校验，`electron-updater` 不会校验证书主体，恶意安装包可被 `quitAndInstall` 静默安装（`autoInstallOnAppQuit=true` 会在退出时自动装）。这是本项目唯一"下载即执行"的通道。
- **修复**：在 `electron-builder.yml` 配 `win.publisherName` 并确保打包产物带签名（NSIS + 签名证书）；`update.ts` 显式设置 `autoUpdater.allowDowngrade=false`（已有）并禁用 `UPDATE_FEED_URL` 的 `http://` 值（只允许 https 且域名固定）；发版脚本 `scripts/verify-release.mjs` 增加签名校验项。
- **置信度**：中——未检查打包产物里的 `app-update.yml`/签名状态（见第 5 节），结论是"未加固/未验证"，不是"已存在漏洞"。

### Low（本机单用户威胁模型下：可接受 / 建议加固）

| 编号 | 标题 | 证据 | 前提 → 影响 | 修复 | 结论 |
| --- | --- | --- | --- | --- | --- |
| L-1 | 后端 token 暴露给渲染进程与同机进程可见 | `apps/desktop/src/main/index.ts:323,353`（`additionalArguments: --backend-token=`）、`apps/desktop/src/main/infrastructure/services/index.ts:9,26`（`process.env.BACKEND_TOKEN`）、`backend.ts:88`（`randomBytes(16)` 每次启动新 token） | A1 读命令行/env 即得 token → 可调用全部 API（含隐私接口、设置读写） | 若要真正隔离 A1，token 不能进渲染进程（改主进程代理所有请求）；当前威胁模型下**可接受**，但需在文档/UI 写明"隐私锁不防本机程序" | 可接受 + 文档化 |
| L-2 | CORS 允许 `Origin: null`，叠加多个免鉴权端点 | `apps/backend/app/shared/config.py`（`cors_origins` 默认含 `"null"`）、`apps/backend/app/shared/constants.py:17-30` | B1 任意网页可用 sandbox iframe 读 `/openapi.json`、`/health`、`/scrape/proxy-image`、`/library/bookmarks/{id}/icon` → 泄露 API 结构、枚举书签图标、把后端当公网图片代理 | 去掉 `"null"`；免鉴权端点加 `Origin`/`Sec-Fetch-Site` 校验；生产态用自定义协议或 `app://` 承载渲染页 | 需修（低危） |
| L-3 | 数据目录迁移不复制 `.secrets.key` → 凭证静默失效 | `apps/backend/app/settings/application/relocate.py:36-37`（`DATA_DIRS`/`DATA_FILES` 无密钥文件）；`apps/backend/app/shared/secret_box.py:25-37`（密钥缺失时**生成新密钥**）、`:65-83`（解密失败返回空串） | 用户迁移数据目录后 TMDB/Bangumi token 全部变"未配置"，无任何提示；旧目录被手动删除后不可恢复 | 迁移时一并复制 `.secrets.key`（或迁移后重新加密写入），并在 UI 提示"需重新填写凭证" | 需修（功能+隐私） |
| L-4 | 设置导出含**明文**凭证 | `apps/backend/app/settings/application/transfer.py:42-70`（`SettingsExport.secrets`）、`apps/backend/app/settings/application/schemas.py:110-121` | 用户主动导出 → 明文 TMDB/Bangumi token 落在任意路径的 `.json` 里（可能被云同步/分享） | 导出时提示"含明文凭证"，或默认不导出 secrets（勾选才带）；导入回写前二次确认 | 可接受 + 提示 |
| L-5 | `/scrape/proxy-image` 免鉴权且是通用公网图片代理 | `apps/backend/app/shared/constants.py:19`、`apps/backend/app/scrape/api/router.py:119-129`、`scrape/application/images.py`（8MB 上限、30s 超时、仅 jpeg/png/gif/webp） | A1/B1 可让后端抓任意公网图片 → 带宽滥用、把本机当代理；对私网/回环已有校验，无法打内网 | 加 token（改为带签名的一次性 URL）或限制每 IP 速率 | 可接受（有上限与私网校验） |
| L-6 | 书签图标端点免鉴权；favicon 抓取缺 `is_global`/`is_reserved` 之外的判定 | `apps/backend/app/library/api/bookmarks.py:200-223`（`GET /{bookmark_id}/icon`，`constants.py:26-27` 免 token）、`apps/backend/app/library/application/bookmark_icons.py:47-60`（`_is_public_host` 只拒 private/loopback/link_local/reserved） | A1/B1 按 id 枚举图标（信息价值低）；host 若为 CGNAT（100.64/10）等非 global 地址可能被放行 → 只发 `https://host/favicon.ico`，影响很小 | 图标端点加 token 或对 id 做不可枚举化；`_is_public_host` 改用 `ip.is_global` 否定式判定 | 可接受 + 小修 |
| L-7 | SSRF 校验未用 `is_global`，且 DNS 解析与连接非原子（rebinding） | `apps/backend/app/shared/utils/ssrf.py:41-70`（`_blocked_ip` 列 is_private/loopback/link_local/multicast/reserved/unspecified，未覆盖 CGNAT/100.64 与部分保留段） | D1 若攻击者控制域名 DNS，可先解析到公网、连接时解析到内网 → 图片抓取路径已用域名白名单 + 手动重定向把风险压得很低 | `_blocked_ip` 改为 `not ip.is_global` 即拒；图片抓取保持白名单；必要时连接后复核对端 IP | 可接受（现有白名单已覆盖主路径） |
| L-8 | `sandbox: false`（preload 持完整 Node 能力） | `apps/desktop/src/main/index.ts:319-324,348-354` | 渲染层若被攻破，preload 进程是"半可信"的 Node 环境，增强了 H-1 的可用性 | 渲染端不依赖 preload 的 Node API 后开启 `sandbox: true`（`epubjs/video.js` 等纯浏览器库通常不需要 Node） | 建议加固 |
| L-9 | CSP 允许 `'unsafe-eval'`/`wasm-unsafe-eval` | `apps/desktop/src/renderer/index.html`（`script-src 'self' 'unsafe-eval' 'wasm-unsafe-eval'`） | 任一 XSS 可执行字符串构造的代码（放大 H-1） | 把 wasm/eval 需求收敛到单独 worker/页面，主窗口去掉 `unsafe-eval` | 建议加固 |
| L-10 | 依赖面：Python 依赖普遍无版本上限；Electron/上游包未做 CVE 核查 | `apps/backend/requirements.txt`（仅 `rapidocr==3.10.0` 等少数钉版本，其余为无上限/下限约束）、`apps/desktop/package.json`（`electron ^44`、`axios ^1.20`、`video.js`、`epubjs`、`three`） | 供应链不可复现；某次 `pip install`/`pnpm install` 可能拉到回归或有漏洞版本 | 生成锁文件（`requirements.txt` 钉版本 + `pnpm-lock.yaml` 已存在则审计）、定期跑 `pip-audit`/`pnpm audit` | **未验证**（本次未联网查 CVE） |

### 已核实的防护（正面结论，不计入问题数）

1. **窗口与导航**：`setWindowOpenHandler(() => ({action:'deny'}))`、`will-navigate` 全部 `preventDefault`、菜单置空（`apps/desktop/src/main/index.ts:361-362`）；无自定义协议、无 `webSecurity:false`/`allowRunningInsecureContent`、无 `ignore-certificate-errors` 等命令行开关（全量 grep 无命中）。
2. **HTML 注入 sink**：渲染端 `v-html`/`innerHTML`/`dangerouslySetInnerHTML` 全量 grep **0 命中**；唯一 `iframe` 是 PDF 阅读器（`components/NovelNativeViewer/index.vue:150`，src 来自本机后端）。
3. **后端鉴权**：默认 token 鉴权 + `secrets.compare_digest` 定长比较；豁免清单集中在 `shared/constants.py:17-30`（`/docs`、`/openapi.json`、`/health`、`/scrape/proxy-image`、书签图标）。媒体 `/content` 走 HMAC 签名 URL（`shared/media_auth.py`，TTL 3600s，`exp`+`sig`，定长比较，签名只覆盖 `/library/` 本地路径）。
4. **端口与监听**：`127.0.0.1` + 随机空闲端口（`services/port.ts getFreePort()`，`services/backend.ts` 启动参数 `--host/--port`）；`BACKEND_HOST` 可覆盖（部署侧注意别设成 `0.0.0.0`）。
5. **凭证加密**：`shared/secret_box.py` 用本机 32 字节密钥 + HMAC-SHA256 计数器流 + tag 校验，DB 内不见明文；docstring 已如实声明"非硬件级保护，防备份泄露/换机失效"——定位准确，不夸大。备份（`settings/application/service.py` `backup_library`）只打包 `library.db` + `library/`，**不含密钥**，与"备份泄露不等于凭证泄露"的设计一致。
6. **SSRF/图片抓取**：域名白名单 + 手动跟随重定向（每跳复验）+ 8MB 上限 + 30s 超时 + 魔数嗅探（`scrape/application/images.py`）。
7. **压缩包路径安全**：漫画/电子书解包只按序号命名写盘，不存在 zip-slip（`library/application/ingest/comic_archive.py:34-39` 等）；备份恢复有 `_safe_member` + 归档大小/成员数/解压总量上限 + `PRAGMA integrity_check`（`settings/application/restore.py`）；游戏存档恢复用 `_safe_target`（`..`/绝对路径拒绝 + `relative_to` 复核，`library/api/game_restore.py:79-89`）。
8. **命令执行无 shell 注入**：全后端 `shell=True` 0 命中；ffprobe/ffmpeg/explorer/Popen 全部参数数组（`media_probe.py:406-421`、`covers/frame.py:26-48`、`health_deep.py:144`）。
9. **日志**：访问日志只记 `method + path`（`shared/middleware/logging.py`），不含 query（媒体签名 `exp/sig` 不落日志）；`/content` 静默；401 只回信封。主进程日志不打印 token（`index.ts:295` 只打印 url）。

## 3. 可接受风险说明（在本机单用户威胁模型下）

1. **同机进程可读 token / 可读文件**：A1 一旦成立，本机文件系统本身无隔离，隐私库文件就在磁盘上。此时"读 token"只是省了一步，因此 L-1 定为"可接受 + 文档化"。若未来要做真正的隐私边界，需要 OS 级加密（DPAPI/凭据保险库）+ 主进程代理列表与内容，属产品决策而非缺陷修复。
2. **设置导出明文凭证**（L-4）：导出是用户显式动作，且应用未声称"导出文件加密"。保留但加提示即可。
3. **免鉴权端点**（L-5/L-6）：`/health`、`/openapi.json`、`/proxy-image`、书签图标在"本机单用户 + 数据非敏感"前提下影响有限；真正需要修的是 `Origin: null` 这一条（L-2），因为它把"任意网页"接进了这个豁免面。
4. **上游内容信任**：应用会把刮削标题/简介/封面当数据渲染，不做 HTML 注入；封面下载走白名单 + 魔数校验。剩余风险是"恶意图片/PDF/EPUB 解析器漏洞"，属第三方库范畴（见第 4 节）。
5. **`ffmpeg`/`Calibre`/`UnRAR` 等外部二进制**：路径参数由本机库内路径构造，无注入点；但这些二进制的来源与版本未审查（未随包分发/未固定版本）。

## 4. 未覆盖 / 存疑

1. **未联网核查 CVE**：L-10 的"过期/高危包"结论一律标注**未验证**；建议 CI 加 `pip-audit` + `pnpm audit` 后再定级。
2. **未验证打包产物的签名状态**：`electron-builder.yml` 是否在生产构建里带 `publisherName`、NSIS 是否签名、`app-update.yml` 指向哪里，需要检查实际产物（本次只读源码，无产物）。
3. **未做动态验证**：未启动后端、未启动 Electron，所有结论为静态代码事实，未验证运行时行为（如 CSP 实际生效范围、iframe 是否被 frame-src 拦、`apply_privacy` 在真实 SQL 下的行为）。
4. **未深查的解析器**：`pypdfium2`（PDF 渲染）、`epubjs`（EPUB 渲染，含 JS 执行）、`video.js`/`@jellyfin/libass-wasm`（字幕/视频）、`onnxruntime`/`tokenizers`/`rapidocr`（模型加载）——恶意文件触发内存安全问题的可能性未评估；建议把"打开外部来源的 PDF/EPUB/CBZ"视为高风险动作，至少隔离到独立进程/关闭 JS。
5. **未深查的入口**：`game_saves.py`/`game_detect.py`（启动游戏用的 `path + args` 由设置导入、`launch_args` 500 字符上限，可能被导入的配置注入参数——需确认是否有二次确认 UI）；`library/api/episode_edit.py`（移动/删除剧集文件时的路径校验）；`settings/application/service.py` 的备份/恢复完整流程。
6. **AI 侧**：`ai/` 里 provider 密钥是否会在报错/日志/prompt 回显；Ollama 本地端口是否可被外部访问（未审）。
7. **隐私过滤**：已核实主入口一致，但未对全部 301 个后端模块做穷举（尤其 `library/api/*` 下按 id 直取的辅助接口，如 `lyrics.py:120`、`game_sessions.py:88` 直接 `session.get(ResourceRow, id)`，未见 private 门，影响低但同类问题可能还有）。
8. **`RUN` 模式竞争**：`app:restart-backend` 会重建窗口并换 token（`index.ts:284-305`），切换窗口期的旧窗口是否仍持有旧 token/旧 URL 未验证。

## 5. 总体结论

1. 默认配置下**没有远程可利用的 RCE 或鉴权绕过**：窗口/导航拦截完整、渲染端无 HTML 注入 sink、后端默认 token + HMAC 媒体签名、SSRF 与解压路径都有实质防护。
2. 最需要修的一条是 **H-1**：渲染进程手里有"任意程序执行 + 任意文件交给系统打开"的能力，并且命令模板来自可导入的设置文件——这是唯一能把内容层问题放大成本机 RCE 的放大器。
3. 隐私库是**产品级软锁而非密码学边界**：M-1（锁定态仍可枚举/读取隐私资源）必须修，M-2（无限速 + 6 位口令）应修，文档需明确"不防同机进程"。
4. 加固顺序建议：M-1 → H-1 → M-2 → L-2/L-3 → M-3 → M-4，其余为纵深与运维项。
5. 整体安全基线**良好**（多处防护做得比常见实现更细，如重定向复验、解压上限、媒体签名、日志不落 query），主要缺口集中在"渲染进程能力面"与"隐私锁的完整性"两处。
