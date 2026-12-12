# 06 · 工程流程、测试与文档一致性审查

- 对象：`D:\Project\资源管理器`（`master`，HEAD `855caae`，`apps/desktop` 版本 0.4.4，工作树 16 项改动未提交）
- 审查日：2026-12-12
- 角色：只读审查。未修改源码/测试/配置，未 commit/stash。

## 范围与方法

**范围**：测试策略与覆盖、门禁与 CI、打包发布链路、可观测性、依赖与供应链、文档漂移（`docs/product/**`、`docs/requirements/**`、`openspec/**`）。

**实际执行**（只读命令）：

| 动作 | 结果 |
|---|---|
| `pytest --collect-only -q apps/backend/tests` | **857 tests collected**（9.48s） |
| 同命令只跑 check.yml 的 12 个文件 | **126 tests**（1.52s）→ PR 门禁覆盖 126/857 = 14.7% |
| `pytest -q tests/test_settings.py` | **15 passed，59.21s**（≈3.9s/例，慢测试样本） |
| `pnpm --filter desktop test` | **65 pass / 0 fail，3.26s**（node v22.23.3） |
| `git status --porcelain` / `git log -12` / `git diff` | 见 §4 第 16 条与漂移表 |
| `node` 扫 `apps/desktop/node_modules` 许可字段 | 未见 GPL/AGPL 直接依赖（仅本地文本，未联网） |
| 逐文件核对 `db.py`、`migrations.py`、`release.mjs`、`verify-release.mjs`、`publish-release.ps1`、`backend.spec`、两个 workflow、`electron-builder.yml`、`.githooks/*`、`e2e/*` | 见各条证据 |

**未执行**：后端全量（约 20–30 分钟）、`pnpm release:win`、CI 实跑、安装包安装/更新、联网 CVE 与许可检索、GitHub 仓库保护规则（无 API 访问）。相关结论标注为「静态推断」。

---

## 发现

### F1【Blocker】升级迁移既无自动备份、也非原子，失败后没有可恢复路径

- **证据**
  - `apps/backend/app/shared/db/db.py:76-96` `ensure_db()`：旧库只调 `_apply_pending_migrations()`，**升级前不做任何快照**。
  - `apps/backend/app/shared/db/migrations.py:17-33` `migrate()`：逐条 `conn.executescript(path.read_text())`，之后才 `INSERT INTO schema_version` 并 `commit`；**没有事务包裹、没有 SAVEPOINT、失败不回滚**。一条迁移含多条 DDL 时，中途失败会留下「部分列已加、版本未记录」的库，下次启动重跑同一条会在已存在的列/表上报错 → 应用再也起不来。
  - 备份只有手动入口：`app/settings/api/router.py:80`（`POST /backup`）、`:88`（`/backup/full`）、`:99`（`/restore/prepare`，`restart_required`）。快照脚本 `scripts/db-snapshot.py` 只被 `.githooks/pre-commit` 调用（开发者提交迁移时），与用户升级路径无关。
  - 迁移数量 76 条（`app/shared/db/migrations/`，最新 `0077_category_privacy.sql`），0.4.x→0.5 一次升级会连跑多条。
- **影响**：用户唯一的资料库在自动升级时无保护；一次迁移异常即「库半迁移 + 无备份 + 无回滚 UI」，属于数据不可恢复级故障。发布流程里的 `restore` 也只能恢复用户自己手动导出的包。
- **建议**：启动迁移前用 `sqlite3.Connection.backup()` 落 `backups/pre-upgrade-<version>-<stamp>.db` 并保留 N 份；每条迁移显式 `BEGIN … COMMIT/ROLLBACK`（拆 statement 执行，不用 `executescript` 的隐式语义）；失败时自动回退旧库、写入可读错误并在 UI 提示「已回滚到升级前快照 + 快照路径」。
- **置信度**：高（代码路径完整可读；未实际注入失败复现）。

### F2【High】发布产物缺 `infra` 依赖，但文档已把 infra 刮削写成「已落地」

- **证据**
  - `apps/backend/app/scrape/application/providers/infra_comics.py:135`、`infra_novels.py:103-106` 在函数内 `from infra.platforms... import ...`（延迟导入，属于**外部可选包**）。
  - `apps/backend/requirements.txt` 无 `infra` / `myloveou-infra-*`；`apps/backend/packaging/backend.spec:12-17` 的 `collect_all` 只含 onnxruntime/tokenizers/pillow_heif/rapidocr，**未收集 infra**。
  - 开发机之所以可用，是因为 venv 里是 **editable 安装**：`apps/backend/.venv/Lib/site-packages/__editable___myloveou_infra_platforms_0_5_0_finder.py`。
  - 运行时后果：`providers/__init__.py` 把 `infracomic` 注册进 `_PROVIDERS` 且 `DEFAULT_ENABLED` 全开，漫画路由 `mangadex → infracomic → bangumi`（同文件 `_SCRAPE_ROUTES`）；`jobs.py:204-216` 对每个渠道 try/except 记 warning，**全渠道都空时聚合抛 `RuntimeError`** → 发布版每次漫画刮削都会因 `ModuleNotFoundError` 记 warning，MangaDex/Bangumi 无结果时整次搜索报错。
  - 文档侧：`docs/product/facts.md:7`、`:146` 与 `docs/requirements/by-type/comic.md:21`、`docs/product/decisions.md:10-18`（D-20261212-02）均写「infra 三源已实现」，**只有** `docs/requirements/by-type/novel.md:5` 注明「依赖本地可编辑安装的 myloveou-infra-*，未安装时只影响该渠道」。
- **影响**：用户装到的 0.4.x/0.5 版里该渠道必然不可用且会污染日志；文档承诺与产物不一致。`test_infra_comics.py` 目前**未跟踪**（`git status`），CI 检查不到。
- **建议**：把 infra 变为显式 optional extra（requirements-optional.txt + spec 的 try/collect），provider manifest 增加「requires」并在缺包时标 unready（`app/settings/application/providers.py:12` 现在只读 manifest，无法反映安装态）；发布包内不注册该 provider；`test_infra_*` 纳入跟踪与 CI。
- **置信度**：高（依赖与注册链可读；未在干净环境实测 import 失败）。

### F3【High】PR CI 只跑 126/857 后端用例；超时上限小于全量耗时；e2e 与 preflight:ci 都不进 CI

- **证据**
  - `.github/workflows/check.yml:46-55` 只跑 12 个测试文件（实测 126 例 / 857 例 = 14.7%）。
  - `.github/workflows/check.yml:16` `timeout-minutes: 25`；后端全量按 `test_settings.py` 实测 3.9s/例外推约 20–30 分钟（`docs/requirements/收尾清单.md:10` 记录 292 例 6m19s，857 例同量级外推 ≈ 18min+），**结构上塞不进 25 分钟**，所以「全量只跑 PR 子集」不是临时妥协而是被迫。
  - 全量只在发版时跑：`scripts/release.mjs:64-68`（`pnpm check:desktop` → `pytest -q tests`），由 `.github/workflows/release-windows.yml:59-60` 调用。
  - e2e（`apps/desktop/e2e/*.spec.ts`，9 条）不在任何 workflow；`pnpm --filter desktop test:e2e`（`apps/desktop/package.json:15`）无 CI 引用。
  - `scripts/preflight-ci.mjs`（CRLF/提示词种子/backend.spec 数据/SUBST 短路径 6 例）只在本地手动 `pnpm preflight:ci`，**未接 check.yml 也未接 release.mjs**（`grep preflight` 只命中 package.json 与脚本自身）。
  - 历史印证：`docs/product/decisions.md:88` 记录过一次 CI `13 failed, 692 passed … 3250.45s`——全量耗时远超 PR 作业预算。
- **影响**：`master` 可以在 731 个后端用例长期红着的状态下持续合并；桌面门禁绿 ≠ 后端绿。这正是 D-20261206-04 / D-20261206-05 两次发版失败的成因类别。
- **建议**：① 引入 `pytest-xdist` + `pyproject.toml` markers（`slow`/`live`/`windows-only`）把全量压到 <20min 后纳入 PR 或至少 nightly + 发版前强制；② PR 用「受影响测试映射」（改动目录 → 测试文件清单）替代固定 12 文件；③ e2e smoke 与 `preflight:ci` 接入 check.yml；④ 把 `release.mjs` 的前置门禁拆成可独立执行的 job，CI 与本地共用。
- **置信度**：高。

### F4【High】发布链路没有「安装包/真实后端」的自动冒烟；tag 与版本一致性只靠本地脚本

- **证据**
  - `scripts/verify-release.mjs`：校验产物存在与大小、`latest.yml` 版本/路径、`app-update.yml`、ffprobe；`smokeFrozenBackend()` 只 `spawn` 冻结后端并请求 `/health`、检查 DB 非空（:82-138）。**不启动 Electron、不装 NSIS、不校验 `.blockmap` 差分内容、不校验签名**。
  - Electron 层唯一自动门禁是 `.github/workflows/check.yml:45` 的 `pnpm --filter desktop smoke:electron`（`apps/desktop/scripts/electron-import-smoke.mjs`）：它**自带 mock HTTP 后端**（`createServer` 返回固定 JSON），跑的是 `out/` 开发构建，不碰真实后端与打包产物。
  - e2e 同样跑开发构建：`apps/desktop/e2e/fixtures.ts` 用 `_electron.launch({args:['.']})`，`e2e/global-setup.ts` 只检查 `out/main/index.js`。
  - tag 版本一致性：`scripts/publish-release.ps1:15-38` 有 x.y.z 校验、发布说明存在性、工作区干净、tag 唯一、只允许 master——**但这是本地脚本**；`.github/workflows/release-windows.yml` 由 `push: tags: v*` 或 `workflow_dispatch` 触发，**没有任何 `GITHUB_REF_NAME` 与 `apps/desktop/package.json` 版本比对**。
- **影响**：中文路径、`perMachine:false`、NSIS 安装目录、首次冷启动、卸载残留、自动更新换版——这些只有真实安装包才暴露的问题全部依赖人工（`docs/product/facts.md:55` 自认「安装与 dev 手工回归待跑」）。手工打 tag 可发布出「标题 v0.5.0、内容 0.4.4」的版本，自动更新会永远认为已是最新。
- **建议**：`release-windows.yml` 第一段加 version gate（`package.json` vs `GITHUB_REF_NAME`，不一致直接 fail）；`verify-release.mjs` 增加 `/S` 静默安装到临时目录 → 启动 → 等待后端 `/health` 与窗口日志 → 卸载 → 校验残留；把 blockmap 与 zip/setup 的一致性纳入校验。
- **置信度**：高。

### F5【High】Python 依赖基本未锁版本，冻结产物不可复现；CI、开发机、发布机三套环境

- **证据**
  - `apps/backend/requirements.txt`：除 `rapidocr==3.10.0` 外全部无版本或仅下限（`fastapi`、`uvicorn[standard]`、`sqlalchemy[asyncio]>=2.0`、`Pillow`、`onnxruntime`、`numpy`、`opencv-python-headless>=4.10`、`tokenizers` 等）；`requirements-dev.txt` 仅 `pytest`、`pytest-asyncio` 无版本；无 `requirements.lock`、无 `--require-hashes`。
  - `check.yml:37-38` 与 `release-windows.yml:42-47` 都是 `pip install -r …`（每次装当天最新）。
  - 开发机还有 editable 的 `myloveou_infra_platforms 0.5.0`（见 F2），CI/发布机没有。
  - 前端侧相反：`pnpm-lock.yaml` 存在且两处都用 `pnpm install --frozen-lockfile`（`check.yml:39`、`release-windows.yml:53`），可复现。
- **影响**：同一 commit 在不同日期构建出不同二进制（onnxruntime/numpy/opencv/Pillow 的行为差异直接影响导入与 OCR）；PyInstaller 冻结结果不可审计，回滚到旧版也无法重建同一产物。
- **建议**：用 `uv lock` / `pip-tools` 生成 `requirements.lock`（含 hash），CI 与 release 只装 lock；可选项（infra）走独立 extra 并在需求文档标注。
- **置信度**：高。

### F6【Medium】只有手动备份，没有定时/保留策略，备份也不含密钥材料

- **证据**：`app/settings/application/service.py:417-460`（`backup_database` 用 sqlite backup API、`backup_library` 全量 ZIP）；`app/settings/api/router.py:80-104`；`app/settings/application/restore.py:102-160`（`apply_pending_restore` 换库、改写 `library_path`、失败回滚）。全仓无定时任务、无保留份数、无「升级前自动备份」。凭证用本机密钥加密（`app/shared/secret_box.py`），备份不含密钥 → 换机/重装后需重填（文档 `facts.md:43` 已承认，但备份 UI 未提示）。
- **影响**：用户误删/库损坏时，能回到的时间点取决于上次手动点按钮；恢复后 AI/刮削凭证全失效且无引导。
- **建议**：启动成功后按「距上次备份 > N 天」自动 `backup_database` 并保留 5 份；备份/恢复页明示「凭证需重填」；`restore` 完成后跳设置页引导。
- **置信度**：高（代码可读）；未验证 UI 是否已有提示（`SystemPathsPanel.vue` 未逐行读）。

### F7【Medium】可观测性缺口：`/health` 版本恒为 0.0.0、渲染进程崩溃无处理、无诊断导出

- **证据**
  - `apps/backend/app/main.py:313`：`return {"status": "ok", "service": "backend", "version": "0.0.0"}` —— 硬编码，不反映桌面版本或构建时间；`verify-release.mjs` 只看 status，所以连发布校验也发现不了。
  - `apps/desktop/src/main/log/index.ts`：electron-log 只 `log.errorHandler.startCatching()`（主进程未捕获异常）；全仓无 `render-process-gone` / `child-process-gone` / renderer `window.onerror` 处理；无错误上报。
  - 无「导出诊断包」能力（`grep -i diagnos` 在 `src/main` 与 renderer 均无命中），用户报障只能自己找 `%APPDATA%/local-resource-manager/logs`。
  - 死配置：`app/shared/config.py:64` `log_file_backup_count: int = 5` 未被任何 handler 使用（handler 按天轮转 + `retention_days=14` prune，见 `app/shared/log.py`）；`log_level`/`log_file_level` 只能改环境变量，设置页无入口。
- **影响**：用户报「打不开/卡住」时无法确认跑的是哪个后端版本、有没有崩溃、崩溃在哪；支持成本高。
- **建议**：打包时注入 `BUILD_VERSION`/commit 到 `/health`；主进程监听 `render-process-gone` 与 `child-process-gone` 写日志；设置页加「导出诊断」（最近 N 个日志 + DB 版本 + 环境信息 + 迁移列表）；删掉或接线 `log_file_backup_count`。
- **置信度**：高。

### F8【Medium】e2e 体量与质量都偏弱：9 条、名为「视觉基线」却不做像素比较、单条巨型用例

- **证据**
  - 9 条用例：`e2e/smoke.spec.ts:11,35,44,52,62`、`sidebar.spec.ts:4,20`、`visual.spec.ts:13`（对 4 个页面各跑一次）、`workspaces.spec.ts:4`。
  - `e2e/visual.spec.ts` 无 `toHaveScreenshot` 基线，只断言 `document.documentElement.scrollWidth - window.innerWidth <= 1` 并 attach 截图 —— **零像素回归能力**，与「视觉基线」的名称不符。
  - `e2e/workspaces.spec.ts:4` 单条用例串起隐私库/书签/提示词/游戏历史/托盘+登录项，失败时无法定位；`workers:1`、`retries:0`（`playwright.config.ts`）。
  - 关键路径（真实导入、播放、回收站、隐私库解锁、设置备份恢复）无 e2e。
- **影响**：桌面层回归实际靠 typecheck + 单测 + 手工；视觉重构无回归网。
- **建议**：`visual.spec.ts` 改为 `toHaveScreenshot` 基线（首次生成入库）；`workspaces.spec.ts` 拆分；补导入/播放/回收站 3 条真实后端 e2e（可用 tmp 库 + 固定 fixture，`scripts/generate-testdata.py` 已有素材）。
- **置信度**：高。

### F9【Medium】主进程零测试：spawn/动态端口/token 注入/updater/退出清理全靠手验

- **证据**：`apps/desktop/src/**/*.test.ts` 共 16 个，其中 `src/main` 下 4 个（`existingFile`、`appRootLayout`、`logDir` 等纯函数；`viewport` 在 renderer）；`src/main/infrastructure/services/`（端口、spawn、停进程）与 `src/main/updater` 无测试；唯一集成覆盖是 F4 所述的 mock 后端 smoke。
- **影响**：后端启动失败、端口占用、token 未注入、更新失败等「桌面壳级」故障没有自动回归；F4 的安装包冒烟缺失与之叠加。
- **建议**：给 spawn/端口分配/健康等待/退出 kill 写单测（mock `child_process`），updater 用注入的 feed 对象测「有更新/无更新/下载失败」三分支。
- **置信度**：高。

### F10【Medium】无代码签名（已文档化）＋ ffprobe 以 GPL-3.0 再分发但合规材料不完整

- **证据**
  - 签名：`release-windows.yml:14-17` 显式 `CSC_IDENTITY_AUTO_DISCOVERY: 'false'`；`apps/desktop/electron-builder.yml` 无 `certificateFile`/`signingHashAlgorithms`/`forceCodeSigning`；`docs/requirements/功能完成度审计-2026-12.md:54` 与 `facts.md:48` 均写「仍未签名」。
  - 许可：`apps/desktop/build/ffprobe/LICENSE.txt` 自述 **License: GPL-3.0**（来自 `@ffprobe-installer/ffprobe` win32-x64 包，构建来源 gyan.dev），但文件只给链接，**未附 GPL 全文、未给书面源码提供承诺/对应构建标识**；仓库无顶层 `LICENSE`。`scripts/copy-ffprobe.mjs` 把这个二进制打进 `extraResources`（`electron-builder.yml`）。
- **影响**：SmartScreen 警告（已文档化，风险已知）；GPL-3 二进制随包分发缺完整合规材料，属于再分发合规风险（本审查不联网核 CVE，仅本地文本）。
- **建议**：补 `build/ffprobe/LICENSE-GPL-3.0.txt` + 明确「对应源码与构建脚本入口」；应用自身加顶层 LICENSE 并在发行说明写明第三方组件清单（含 ffprobe 版本）；签名证书到位后把 `forceCodeSigning: true` 打开，避免静默产出未签名包。
- **置信度**：中高（许可结论来自随包 LICENSE 文本，未做法律核验）。

### F11【Medium】flaky 结构性风险：临时目录清理、无 pytest 配置、无并行

- **证据**
  - 123 处 `tempfile.TemporaryDirectory(`，仅 11 处带 `ignore_cleanup_errors=True`；其余在 Windows 上遇未 dispose 的 engine / SQLite WAL 句柄会 `PermissionError` 于 teardown（`test_app_performance.py:54-56`、`test_ai_search.py` 已各自特判）。
  - 无 `pytest.ini`/`pyproject.toml`/`setup.cfg`：无 `testpaths`、无 markers、无 `timeout`、无 `asyncio` 模式声明；`pytest-xdist` 未安装（`import xdist` 失败）。
  - 网络/时间类：38 个测试文件用 respx/httpx_mock/AsyncMock；`sleep` 仅 4 处（0.05/0.01/0）；无 `perf_counter` 断言（`test_app_performance.py` 名字误导）。`conftest.py` 只有 `SM_RECYCLE_FILES=0`。
  - 端口：e2e 串行且后端动态端口，`verify-release` 用 `freePort()` —— 端口类风险低。
- **影响**：857 例串行约 20–30 分钟，无法按耗时切分/并行；Windows 清理失败会造成随机红灯，进而强化「重跑再说」的习惯（`decisions.md:98` 已明确反对该习惯）。
- **建议**：加 `pyproject.toml`（markers: `slow`/`live`；`filterwarnings`；`timeout=120`），全仓统一 `ignore_cleanup_errors=True` 或封装 `make_tempdir()` 夹具，引入 `pytest-xdist -n auto`。
- **置信度**：中高（清理失败未实测复现，依据模式与既有特判）。

### F12【Medium】门禁可被静默绕过，`preflight:ci` 与 required checks 缺位

- **证据**：`.githooks/pre-push:11-15` 显式提供 `SKIP_GATES=1`；两处 hook 均可 `git commit/push --no-verify` 跳过；pre-commit 还会在「找不到后端 venv」时阻止提交（`.githooks/pre-commit` 末段），即门禁强弱取决于本机环境而非仓库事实；`preflight:ci` 不在 CI（见 F3）；仓库内无 branch protection / required checks 的可见证据（无 API 访问，无法验证）。
- **影响**：「门禁绿」只能证明最后一次本地执行，不能证明提交内容；短路径/CRLF 这类环境问题仍可能只在发布时暴露（D-20261206-04/05 即此类）。
- **建议**：把 `preflight:ci` 的三个检查（EOL、种子数据、SUBST 短路径）移到 CI 前置 step；`SKIP_GATES` 改为必须写理由文件并进日志；在 GitHub 上把 `Pull Request Checks` 设为 required。
- **置信度**：高（脚本可读）；仓库设置未验证。

### F13【Medium】文档自相矛盾：同一份 facts 既说「已完成 Electron 全量手验」又说「仍缺 11 项手验」

- **证据**：`docs/product/facts.md:16`「已交付（代码在库内，2026-10-25 完成 Electron 全量手验）」；同一文件 `:155`「**仍缺** … 完整 E2E 与 11 项 Electron 手验」；`docs/requirements/收尾清单.md:24-40` 列出 11 项待人工验收（含 `production-packaging` 8.2「安装启动、zip 启动、dev 回归（由用户执行）」）。
- **影响**：「已完成/待验收」两套结论并存，下游（发版决策、需求排期）会各取所需；这条也是「文档漂移」里唯一直接影响验收结论的矛盾。
- **建议**：以收尾清单为准，把 `facts.md:16` 改为「10-25 完成首轮手验，11 项收尾验收待跑」；11 项完成后统一改口。
- **置信度**：高。

### F14【Low】账目陈旧与锚点失效：`292 passed`、`README.md:80`

- **证据**：`docs/requirements/收尾清单.md:10`「后端全量 292 passed + 2 subtests（6m19s）」，现为 857 collected，且该表被 `功能完成度审计-2026-12.md:58` 当作证据引用；`功能完成度审计-2026-12.md:73` 引用 `README.md:80`，而 `docs/requirements/README.md` 只有 54 行；`:68` 引用的 `consumption-and-players.md:22` 现为空行（真实内容在 `:25-30`）。
- **影响**：审计文档的每条「过期文档」定位都需人肉重找，漂移清单本身不可核验。
- **建议**：审计文档改用「文件 + 小节标题/表格行键」定位；收尾清单的数字标注「截至 2026-10-27」并注明已被取代。
- **置信度**：高。

### F15【Low】OpenSpec 账目长期挂起：17 个 in-progress change，基线仍写已删除的 download 路由

- **证据**：`openspec/changes/` 17 个未归档（`anime-av-types` 14/19、`app-update` 16/17、`production-packaging` 16/17、`library-workspace` 45/48、`style-visual-refresh` 9/12 等），`archive/` 11 个；`docs/requirements/功能完成度审计-2026-12.md:104` 自认「待处理」。`openspec/baseline.md:20`「library / scrape / download 为 router 前缀」——**代码中已无 download 模块**（`app/` 下只有 `ssrf.py` 的 magnet 拒绝与 relocate 的 `downloads` 目录常量），`facts.md:24` 已记录下载移除（D-20261007-01）。
- **影响**：变更账目与「已确认约束」真源都含过期项，违反 `baseline.md` 自己「只写已确认约束」的约定。
- **建议**：按 G5（archive 仅用户要求）请用户一次性裁决 17 个 change 的归档/降级；把 `baseline.md:20` 的 download 删掉。
- **置信度**：高。

### F16【Medium】工作树混批：文档已写 infra、provider 与测试未入库

- **证据**：`git status` 显示 `M docs/product/facts.md`、`M docs/product/decisions.md`（新增 D-20261212-02）、`M docs/requirements/by-type/comic.md`、`M …/ScrapeSettingsPanel.vue`、`M providers/__init__.py`、`M tests/test_bilibili_scrape.py` 等，同时 `?? apps/backend/app/scrape/application/providers/infra_comics.py`、`?? apps/backend/tests/test_infra_comics.py` —— **代码与测试尚未跟踪**（`infra_comics.py` 不在 HEAD），而文档已写成「已实现（6 tests passed）」。
- **影响**：此刻任何「按 tag 发布」的产物都不含该功能，但同批文档会随提交进入发行说明；本地全量测试也覆盖不到未跟踪文件（同时 `architecture_baseline.json` 已改，说明改动是有意为之但尚未入库）。属于一次性风险，但一旦只提交文档就变成永久性「文档已实现、代码缺失」。
- **建议**：把 provider + 测试 + 文档作为一个提交入库（或先撤文档），并在 CI 加「docs 声称的功能文件必须被跟踪」的粗检（如 decisions 落点路径存在性检查）。
- **置信度**：高。

---

## 测试缺口清单（按风险排序）

| # | 缺口 | 现状证据 | 为什么关键 |
|---|---|---|---|
| 1 | 升级迁移失败/半迁移回滚 | 857 例中无一例构造「旧版本库 + 新迁移」或注入失败；测试都是先 `migrate(conn)` 建全新库（如 `test_ai_search.py:49`） | 对应 F1，唯一数据源，失败即不可恢复 |
| 2 | `apply_pending_restore` 恢复主流程 | `tests/test_settings.py:209-271` 只覆盖 `backup_*`/`prepare_restore` 拒绝分支/`_update_library_setting`；`restore.py:102-160` 无任何测试引用 | 恢复是「库坏了」的最后一道门 |
| 3 | 打包产物冒烟（安装/启动/卸载） | `verify-release.mjs:82-138` 只起冻结后端 `/health`；无安装包用例 | 对应 F4，中文路径/NSIS 问题只能人工发现 |
| 4 | 主进程 spawn/端口/token/退出/updater | `src/main` 4 个测试均为纯函数；`infrastructure/services`、`updater` 无测试 | 桌面壳故障 = 应用打不开 |
| 5 | 导入失败回滚与磁盘异常（ENOSPC/EACCES/中断） | 有导入 job/进度测试（`test_import_progress.py`），无磁盘写失败、权限拒绝、进程中断恢复用例 | 导入是主链路，失败回滚错误会留脏数据 |
| 6 | 刮削超时/重试/渠道异常 | `test_scrape_queue_contract.py` 覆盖队列契约；`jobs.py:204-216` 的多渠道聚合失败无单测 | 直接对应 F2 的发布态表现 |
| 7 | 备份与恢复的一致性（备份过程中写入、快照与资源目录不同步） | `backup_library` 全量 ZIP + `backup_database` 无并发/原子性测试 | 恢复后可能「库指向的文件不存在」 |
| 8 | 隐私库升级路径 | `test_privacy_vault.py` / `test_category_privacy.py` 存在，但无「0064/0077 之前的老库升级后锁定态过滤是否生效」 | 隐私泄漏属安全级回归 |
| 9 | e2e 关键用户路径 | 9 条 e2e 覆盖侧栏/搜索/设置/4 页溢出/单条 workspace；无真实导入、播放、回收站、解锁、备份恢复 | 对应 F8，是唯一跨进程集成层 |
| 10 | 日志轮转与保留 | `app/shared/log.py` 的 14 天 prune、`backend.error-*`/`operations-*` 分流无测试 | 磁盘占满/取证能力 |

**测试金字塔画像**：后端 857（`unittest`+`TestClient` 为主，集成偏重）∶ 桌面前端单测 65（纯函数/store）∶ e2e 9 + mock 后端 Electron smoke 1。中间层（主进程/后端契约以外的组件集成）近乎空白，呈「哑铃形」而非金字塔。

---

## 文档漂移清单

| # | 文档位置 | 声称 | 代码反证 | 判定 |
|---|---|---|---|---|
| 1 | `docs/product/facts.md:7`、`:146`；`docs/requirements/by-type/comic.md:21`；`docs/product/decisions.md:10-18` | 漫画 infra 三源刮削「已落地/已实现」 | `requirements.txt` 无 `infra`；`apps/backend/packaging/backend.spec:12-17` 未收集；`infra_comics.py:135` 惰性导入外部包；venv 内为 editable 安装（`__editable___myloveou_infra_platforms_0_5_0_finder.py`）；`infra_comics.py` 未跟踪 | **声称已实现，发布产物缺失** |
| 2 | `docs/product/facts.md:16` | 「2026-10-25 完成 Electron 全量手验」 | 同文件 `:155`「仍缺 … 11 项 Electron 手验」；`收尾清单.md:24-40` 11 项待验 | **文档内部矛盾** |
| 3 | `docs/product/facts.md:104` | 词条统计/删除「尚未实现」 | `apps/backend/app/library/api/categories.py:26-64` 已有 `POST`/`PATCH`/`DELETE`（分类侧删除已实现）；`tags.py:12` 仅 `GET`（标签侧确实未实现） | **部分相反，需分侧表述** |
| 4 | `openspec/baseline.md:20` | 「library / scrape / download 为 router 前缀」 | `app/` 下无 download 模块；`facts.md:24` 已记录下载移除（D-20261007-01） | **基线含已删除组件** |
| 5 | `openspec/baseline.md:33` | 媒体豁免包含 `/content`（未提签名） | `app/shared/media_auth.py:25-58` 已有 path-bound HMAC + 过期；`facts.md:66` 已写「短期签名 URL」 | **基线未同步新机制（措辞级）** |
| 6 | `docs/requirements/功能完成度审计-2026-12.md:57`、`:102` | 「无完整组件/E2E」「完整 E2E 未完成，仅 typecheck/build + 手工」 | `apps/desktop/e2e/` 4 spec / 9 用例；`apps/desktop/package.json:15` `test:e2e`；CI 已跑 mock 后端 Electron smoke（`check.yml:45`） | **已实现但文档写成没有**（覆盖弱≠无） |
| 7 | `docs/requirements/功能完成度审计-2026-12.md:73`、`:68` | 引用 `README.md:80`、`consumption-and-players.md:22` | `docs/requirements/README.md` 共 54 行；`consumption-and-players.md:22` 为空行 | **锚点失效** |
| 8 | `docs/requirements/by-area/consumption-and-players.md:29` | 幻灯片/画廊连看「未实现」 | `apps/desktop/src/renderer/src/components/ImageViewerOverlay/index.vue:242-253`（`toggleSlideshow` + 3000ms 定时）、`:157-158` | **已实现但文档未更新** |
| 9 | `docs/requirements/收尾清单.md:10` | 后端全量「292 passed（6m19s）」为门禁证据 | 实测 `857 collected`（2026-12-12） | **数字陈旧，且被审计文档当证据引用** |
| 10 | `docs/requirements/by-type/novel.md:5` vs `facts.md:7/146` | novel 注明「依赖本地 editable 安装」，漫画/facts 未注明 | 两者用的是同一外部包 `infra`（`infra_novels.py:103-106`、`infra_comics.py:135`） | **同一机制两处口径不一致** |
| 11 | `openspec/baseline.md:19` | 「地址由主进程注入，不写死 8000」 | `apps/desktop/src/renderer/src/infrastructure/http/client.ts:33`、`http/assistant.ts:69` 保留 `http://127.0.0.1:8000` 兜底字面量 | **不变量存在兜底例外（风险低）** |
| 12 | `docs/requirements/功能完成度审计-2026-12.md:104` | `style-visual-refresh` 9/12、`episode-cover-subtitle` 19/20、`library-workspace` 45/48 | `tasks.md` 实测 9 done/3 open、19/1、45/3 —— **与文档一致** | 无漂移（列出以示已核对） |

---

## 未覆盖 / 存疑

1. 未跑后端全量（约 20–30 分钟）与 `pnpm release:win`，未在 CI 实跑；F3/F4 的耗时与失败推断来自文档记录 + 单文件实测外推。
2. 未实际注入迁移失败复现 F1；结论来自 `migrate()` 的控制流（无事务/无快照）而非运行证据。
3. 未联网检索 CVE 与依赖许可；F10 的 GPL 结论仅基于随包 `LICENSE.txt` 文本，未做法律判断。
4. 未验证 GitHub 侧 branch protection / required checks / tag 保护（无 API 访问），F12 的「无服务端强制」只是「仓库内无证据」。
5. 未复核 D-20261212-02 声称的「真实搜索 10 条、详情与封面下载成功」（需要外部 `infra` 包与网络，且该包未入库）。
6. `latest.yml` / `.blockmap` 的实际内容未校验（本地 `release/` 有 0.4.4 产物，但差分更新是否可用未验证，与 `功能完成度审计:55` 的「未验证」一致）。
7. 未逐条读 `apps/desktop/e2e/*.spec.ts` 全文（只确认用例点与断言形态），e2e 断言强度可能略低于本报告描述。
8. 未读 `apps/desktop/src/renderer/src/components/SettingsModal/SystemPathsPanel.vue`，F6「UI 未提示凭证需重填」为静态推断。

---

## 总体结论

1. 工程流程的骨架是好的：单入口 `check:desktop`、pre-commit 迁移快照、pre-push 快测、release 全量 + verify 冻结后端、发布脚本校验版本/说明/干净工作区，这些超过多数同类项目。
2. 但「门禁绿」的覆盖面被高估：PR CI 只跑 126/857 后端用例，e2e 与 `preflight:ci` 不在流水线，全量只在发版时跑；25 分钟上限使全量结构上无法进 PR。
3. 最高风险不在测试数量而在**发布与升级路径**：迁移无备份无原子性（F1）、发布包缺 `infra` 依赖而文档已宣告（F2）、安装包从未自动冒烟（F4）、Python 依赖未锁（F5）。
4. 文档漂移集中在「已实现却写未实现」（E2E、幻灯片、分类删除）与「已宣告却缺产物」（infra、Electron 手验），且审计文档自身的行号锚点已失效，使漂移清单难以复核。
5. 建议优先级：F1 → F2/F5 → F3/F4 → F6/F7 → 文档批量同步（漂移表 1/2/3/6/8/9 一次性改完）。
