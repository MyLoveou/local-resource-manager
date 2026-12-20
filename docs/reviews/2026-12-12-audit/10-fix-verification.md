# 本批修复独立验收（t18）

> 验收人：verifier（独立于实现者）
> 日期：2026-12-12
> 方式：只读验证 + 实跑命令。未修改任何源码/测试/配置，未 commit/stash，未启动常驻服务。
> 结论：**7 项修复全部通过；全量后端 885 passed / 1 skipped / 25 subtests；前端 typecheck、lint、build、openapi 契约全绿。** 有 8 条非阻塞风险，其中 1 条需要队长决策（R1 空 token 下 CORS 放行语义）。

---

## 1. 验收范围与方法

| 项 | 内容 |
| --- | --- |
| 修复项 | B1 路由双前缀、B2 迁移事务化+迁移前快照、F3 导入短事务+协程失败清理、F4 隐私 content 守卫+CORS null+解锁退避、F6 刮削超时+网络阶段移出写锁、F9 键盘可达、F7 依赖锁定+infra 进包+发布校验 |
| 判定口径 | 通过 = 代码路径与自述一致 **且** 有独立实跑证据；部分通过 = 主路径成立但缺一项证据；失败 = 与自述矛盾或可复现破坏 |
| 信任基线 | 不采信实现者自述，每条都重新读代码并各自跑命令（含自建最小实验） |
| 环境 | Windows；`uv` 不可用（`uv: command not found`）→ 统一用 `apps/backend/.venv/Scripts/python.exe -m pytest`；pnpm 11.22.0 |

---

## 2. 结论摘要

| 修复 | 判定 | 一句话证据 |
| --- | --- | --- |
| B1 路由双前缀 | ✅ 通过 | `app.openapi()` paths=222 / ops=287，`/library/novel/ocr`、`/library/novel/ocr/engine`、`/library/resources/{id}/lyrics` 均存在且无双前缀 |
| B2 迁移事务化+快照 | ✅ 通过 | 自建实验：坏脚本 → `MigrationError`，ALTER/INSERT 均回滚，version 停留 1，0003 未执行 |
| F3 导入短事务+清理 | ✅ 通过 | 当前完整工作树重跑导入/番剧/漫画/游戏组 122 passed（t13 临时副本疑虑解除）；全量 885 绿 |
| F4 隐私 content 守卫 | ✅ 通过（含 R1 风险） | content/音轨四端点均前置 `is_visible`；生产态 token 链完整（见 §3.4） |
| F6 刮削超时+写锁边界 | ✅ 通过（含 R3 小瑕） | 三段式：短写→锁外网络→短写；作业级默认 120s、单请求 60s/connect 10s |
| F9 键盘可达 | ✅ 通过 | PhotoRow `keydown.enter/space` → `open`；四处入口全接线（含 ResourceBrowser 原先 `@open` 无人消费） |
| F7 依赖锁定+infra 进包 | ✅ 通过（部分项未实跑） | `[lock] OK`；冻结包 `--check-infra` 指向 `_internal/infra` 且 5 模块 true |

全量门禁数字：

- 后端 `pytest -q`：**885 passed, 1 skipped, 19 warnings, 25 subtests passed in 512.05s (0:08:32)**，exit 0
- 前端 `pnpm --filter desktop typecheck`：exit 0；`lint`：exit 0；`gen-api-types.mjs --check`：`[openapi] OK：类型声明与后端一致（17185 行）`；`build`：exit 0（built in 1.63s）

---

## 3. 逐项证据

### 3.1 B1 路由双前缀（原 09-verification B1）

代码核对：

- `apps/backend/app/library/api/lyrics.py`：`router = APIRouter(tags=["library"])`（去掉了自带 `prefix`）
- `apps/backend/app/library/api/novel_ocr.py`：`router = APIRouter(prefix="/novel/ocr", ...)`，路由改为 `@router.get("/engine")`、`@router.post("")`

实跑（`import app.main; app.main.app.openapi()`）：

```
paths 222  ops 287
HIT /library/novel/ocr
HIT /library/novel/ocr/engine
HIT /library/resources/{resource_id}/lyrics
--- double prefix: []
dup operationIds: {}
```

判定：**通过**。222 个 path 与 t17 的 api-inventory 口径一致。

### 3.2 B2 迁移事务化 + 迁移前自动快照

代码核对（`apps/backend/app/shared/db/migrations.py`、`db.py`）：

- 新增 `MigrationError`、`applied_versions()`、`pending_versions()`、`_apply_script()`：`conn.executescript(f"BEGIN IMMEDIATE;\n{sql}\n")` → `_record_version()` → `conn.commit()`，异常走 `_rollback()`
- `_touches_foreign_keys()` / `_foreign_keys_enabled()`：DROP/RENAME/PRAGMA 时在事务外关外键
- `db._apply_pending_migrations()`：先 `pending_versions(conn)`，`database_file_ready()` 为真时 `_snapshot_before_migration()`；快照失败抛 `MigrationError("迁移前自动快照失败，已拒绝迁移（数据库未改动）：…")`；`MigrationError` 附带 `；迁移前快照：{snapshot}`

独立实验（不依赖实现者的 6 个用例，自建临时迁移目录 monkeypatch `MIGRATIONS_DIR`）：

```
脚本 0001 建表 t(a) / 0002 "ALTER TABLE t ADD COLUMN b; INSERT ...; THIS IS NOT SQL;" / 0003 建表 u
→ MigrationError: 迁移 0002_b.sql 失败，已回滚到执行前状态，可修复后重试：near "THIS": syntax error
versions: [1]
t columns: ['a']      # ALTER 已回滚
t rows: 0             # INSERT 已回滚
u exists: False       # 0003 未执行
in_transaction: False
```

判定：**通过**。原子性、可重试、快照前置三条均成立。

### 3.3 F3 导入短事务 + 协程失败清理

代码核对：`_run_pooled` 用 `asyncio.wait(..., FIRST_EXCEPTION)` 监视，异常即取消其余并 `gather(*pending, return_exceptions=True)` 收尾，抛 `ImportBatchFailed`；`_ingest_one`/`_ingest_series`/`_ingest_game`/`comic_import` 先 `.staging-<token>` 复制 + ffprobe（事务外），再短事务内 `create → ResourcePackage.promote() → add_file/组织 → commit`，异常 rollback 并删暂存根。

**重点：t13 的回归是在"还原他人改动"的临时副本里跑的，本次在当前完整工作树重跑：**

```
pytest -q tests/test_import_concurrency.py tests/test_import_execution.py tests/test_import_ingest.py
  tests/test_import_preview.py tests/test_import_progress.py tests/test_import_short_transaction.py
  tests/test_av_import.py tests/test_comic_archive.py tests/test_comics.py tests/test_infra_comics.py
  tests/test_series_ingest.py tests/test_series_title.py tests/test_series_flat_ova.py
  tests/test_series_extra_title.py tests/test_series_subfolders.py tests/test_game_detect.py
  tests/test_game_sessions.py
→ 122 passed, 4 subtests passed in 50.08s
```

判定：**通过**，且 t13 的"临时副本"保留意见可以撤销——当前完整工作树下同组用例全绿，全量 885 也覆盖了这批文件，未出现相互干扰。

### 3.4 F4 隐私 content 守卫 + CORS null + 解锁退避

代码核对：

- `resources.py:170-192`：`get_resource_content` / `get_resource_file_content` 在取文件前 `if not await resources.is_visible(resource_id): raise HTTPException(404, "file not found")`（与"文件不存在"同文案，不泄露存在性）
- `audio.py:42-78`：`audio_tracks` / `audio_stream` 同样前置 `is_visible`
- `repositories_resources.py:377-388`：`is_visible()` 解锁态直接 True，否则 `apply_privacy(select(ResourceRow.id).where(...))` —— 与列表/详情/搜索同一判据
- `shared/config.py:24-33`：`cors_origins` 移除 `"null"`，注释说明改由中间件逐请求放行
- `shared/middleware/file_origin.py`（新增）：非 `null` Origin 直接透传；`null` + OPTIONS → 204 预检；`null` + 实际请求 → 仅当 Bearer `compare_digest` 命中 **或** `verify_media_path` 通过才补 `Access-Control-Allow-Origin: null`
- `privacy_gate.py`：`MAX_FAILURES=5` / `FAILURE_WINDOW_SECONDS=30`，`note_failure()` 触发 `_blocked_until`；`lock()` 刻意不清计数（防"反复 lock 绕过退避"）
- `privacy.py`：`unlock()` 未配置与密码错同一条 403 `password is incorrect`；超限 429 + `Retry-After`

**生产态有效性验证（关键，否则中间件等于空转）**：

```
apps/desktop/src/main/infrastructure/services/backend.ts:91   BACKEND_TOKEN: token
apps/desktop/src/main/infrastructure/services/index.ts:9,26   process.env.BACKEND_TOKEN = backend.token
apps/desktop/src/main/index.ts:323,353                        additionalArguments: --backend-token=…
apps/desktop/src/preload/index.ts:72                          token: readArg('backend-token') ?? …
apps/desktop/src/renderer/src/infrastructure/http/client.ts:44  Authorization = `Bearer ${token}`
```

链路闭合：打包版主进程给后端注入 `BACKEND_TOKEN`、给渲染页注入 `--backend-token`，渲染层每个请求带 Bearer，中间件因此放行。动态证据：新增 `tests/test_privacy_content_gate.py` 在全量绿中。

判定：**通过**，但见 R1（空 token 语义）。

### 3.5 F6 刮削超时 + 网络阶段移出写锁

代码核对：

- `queue.py` 重构为 `_run_job`：① `background_write()` 内取任务/领 task 行/`prepare_search`；② 锁外 `_search_with_timeout`；③ `background_write()` 内 `finish_search`/`fail_search`，最后 `_finish_task` 收尾（再兜一次独立路径，避免 task 行留 running）
- 默认值：`DEFAULT_JOB_TIMEOUT_SEC=120`（`SCRAPE_JOB_TIMEOUT=0` 关闭）；`http_defaults.py` 单请求 total 60s / connect 10s（`SCRAPE_HTTP_TIMEOUT`/`SCRAPE_CONNECT_TIMEOUT`，非法值回落默认）
- 原实现在 `background_write()` 内跑整个 `run_search`（含全部网络），是 02-H2 的根因；现已拆开

判定：**通过**（R3 为小瑕）。

### 3.6 F9 键盘可达（WCAG 2.1.1-A）

代码核对：

- `PhotoTimeline/PhotoRow.vue`：新增 `@keydown.enter.prevent` / `@keydown.space.prevent` → `onActivate()` → `emit('open', id)`（与双击同路径，`.prevent` 避免合成 click 造成"打开+选中"双触发）；新增 `.photo-tile:focus-visible` 焦点环
- 事件链：`JustifiedMediaGrid/index.vue:16` `@open="$emit('open', $event)"` → `PhotoTimeline/index.vue:103`（网格）与 `:192`（时间线行）均 `@open="openPhoto"`
- `ResourceBrowser/index.vue:34` 补 `@open="handleCardOpen"`（原先 `@open` 完全无人监听，鼠标只能靠"二次点击已选中项"）；`handleCardOpen` 来自 `useResourceBrowserActions`（index.vue:197）
- `CollectionDetail/index.vue:118` 补 `@card-open="onCardOpen"`；`hooks/useCollectionDetail.ts` 新增 `onCardOpen()`（不要求先选中，直接 `openResource`）

判定：**通过**。四个入口全部覆盖；`typecheck`/`eslint`/`prettier`/65 前端单测均绿。仍无组件测试基建（无 @vue/test-utils/jsdom），故键盘行为只有编译期与代码证据，无自动化用例——这是遗留，不是失败。

### 3.7 F7 依赖锁定 + infra 进包 + 发布校验

代码与实跑：

```
python apps/backend/scripts/lock_requirements.py --check
→ [lock] OK：lock 与当前依赖一致
requirements.txt: --find-links apps/backend/vendor/infra
                  myloveou-infra-core==0.5.1
                  myloveou-infra-platforms==0.5.1
packaging/backend.spec: 解 vendored wheel → sys.path.insert → 断言 infra.__file__ 在临时目录下
                        → wheel 内 .py 全进 hiddenimports、数据文件进 datas（assert 6 模块/3 数据文件）
.run_server.py: --check-infra
```

冻结产物自检（**真实 dist**，不是源码态）：

```
apps/backend/dist/source-manager-backend/source-manager-backend.exe --check-infra
→ {"ok": true,
   "infra": "...\\dist\\source-manager-backend\\.\\_internal\\infra\\__init__.py",
   "modules": {"infra.platforms.comics": true, "infra.platforms.novels": true,
               "infra.platforms.ciweimao.api": true, "infra.platforms.fanqie.api": true,
               "infra.platforms.qidian.api": true},
   "errors": []}
```

对照源码态：`python run_server.py --check-infra` 解析到 `D:\Project\infra\infra-core\src\infra\__init__.py`（editable），**说明"包内 infra 来自 vendored wheel"这一条只能靠冻结包证明，实现者的断言设计是对的**。

CI 安装点已统一（6 处）：`check.yml:51,103,162`、`nightly.yml:46,87`、`release-windows.yml:47` 均调 `node scripts/install-backend-deps.mjs`；`requirements.lock`(78 行)/`requirements-dev.lock`(87 行) 存在且 `--check` 通过。

判定：**通过**；`verify-release.mjs` 的 NSIS 安装/启动冒烟本次未实跑（见 §6）。

---

## 4. 全量测试与门禁

| 命令 | 结果 |
| --- | --- |
| `apps/backend/.venv/Scripts/python.exe -m pytest -q` | **885 passed, 1 skipped, 25 subtests, 512.05s**，exit 0 |
| `pnpm --filter desktop typecheck` | exit 0 |
| `pnpm --filter desktop lint` | exit 0 |
| `node apps/desktop/scripts/gen-api-types.mjs --check` | `[openapi] OK：类型声明与后端一致（17185 行）` |
| `pnpm --filter desktop build` | exit 0，built in 1.63s |
| 导入/番剧/漫画/游戏组 17 文件 | 122 passed, 4 subtests, 50.08s |
| `lock_requirements.py --check` | `[lock] OK` |
| 冻结后端 `--check-infra` | `ok: true`，5 模块 true |
| `git status --porcelain` | 71 项（53 修改 + 新增未跟踪），`53 files changed, 1676 insertions(+), 404 deletions(-)` |

`gen-api-types --check` 一致，说明 B1 的路由重排没有让前端生成类型与后端脱节（这是最容易漏的一条，已单独验证）。

CI 结构核对（`check.yml`）：3 个 job —— `desktop`（:23）、`backend-contract`（:80，含 `pytest` 契约子集 + `pnpm preflight:ci`）、`backend-tests`（:142，`matrix.shard [0,1]`，按文件名排序奇偶切分，:164-180）；`nightly.yml` 承载 e2e。与 t14/F5 自述一致。

---

## 5. 工作树 diff 范围与卫生

| 检查 | 结果 |
| --- | --- |
| 密钥/环境文件（`.env`/`*.key`/`*.pem`/`*.pfx`/`secret*`） | **0 命中** |
| 调试残留（`pdb.set_trace`/`breakpoint(`/应用代码 `console.log`） | **0 命中**（仅 `scripts/verify-release.mjs` 的 CLI 输出 `[verify] …`，属预期） |
| `docs/reviews/` | 整目录未跟踪（`?? docs/reviews/`），未被实现者改写；新增 `10-b2-migration-fix.md` 为 t10 的交付报告，属预期 |
| `docs/product/` | `decisions.md` +10 行（新增 D-20261212-02 漫画 infra 三源决策，属该特性配套）、`facts.md` +38/-6（F10 口径校正） |
| 越界迹象 | 未发现与修复项无关的源码改动；改动面覆盖 workflow/backend/desktop/docs/scripts 五处，与 7 项修复一一对应 |

补充一条实现者未声明的文档改动：`docs/requirements/README.md`、`by-area/metadata-and-scraping.md`、`by-type/comic.md` 各 1 行（合计 -3/+3），内容为口径修正，属 F10 同类工作，建议实现者在交付说明里补一句。

---

## 6. 未实跑的检查项（诚实边界）

| 未跑 | 原因 | 影响 |
| --- | --- | --- |
| PyInstaller 重新构建 | 冻结产物已存在且 `--check-infra` 通过；重建 ~78s 且与本批 diff 无直接关系 | 若 spec 改动晚于 dist 构建，dist 证据可能过期。**建议发版前重建一次**（已知风险） |
| `verify-release.mjs` 全链路（NSIS 静默安装→启动 Electron→卸载） | 需真实安装包与 release 目录产物，属发布机动作 | t16 自述用 0.4.4 产物跑通过，本次未复验 |
| `pnpm --filter desktop test:e2e` | 需 Electron 会话 + 显示环境 | e2e 已移入 nightly，PR 门禁不含 |
| CI 实跑（GitHub Actions） | 本地无 actionlint、无 runner | 分片/缓存/路径在 runner 上的差异未验证（t14 也列为置信度风险） |
| Windows 临时目录清理实测 | 需反复中断导入制造残留 | F3 的暂存目录清理只在单测断言层面验证 |

---

## 7. 仍存风险清单

| ID | 严重度 | 风险 | 证据/复现 | 建议 |
| --- | --- | --- | --- | --- |
| R1 | **中（需队长定性）** | `settings.token` 为空时 `file_origin._trusted()` **直接返回 True**，任意 `Origin: null` 页面（沙箱 iframe / `data:` / `srcdoc`）可读到响应体 | `app/shared/middleware/file_origin.py` `if not token: return True`；`main.py:181` 打印"BACKEND_TOKEN 未配置：本次启动不校验鉴权（仅限本机开发）" | 打包态有 token（证据见 §3.4）故生产可控；但"用户手动 `python run_server.py` + 浏览器访问"这一开发/救援路径无保护。建议：`--no-token` 时显式打印"该模式对任意本地网页开放"，或在 `file_origin` 对空 token 仅放行 `127.0.0.1` 直连（非 null Origin） |
| R2 | 低 | 迁移前快照无轮转、时间戳精度到秒 | `settings/application/service.py:421` `backup_database` 写 `backups/library-YYYYmmdd-HHMMSS.db` | 每次升级一条可接受；补"保留最近 N 份"或毫秒级时间戳 |
| R3 | 低 | `SCRAPE_JOB_TIMEOUT` 非数字会在**导入时**抛 `ValueError`（模块级 `int(os.getenv(...))`） | `queue.py` `JOB_TIMEOUT_SEC = int(os.getenv("SCRAPE_JOB_TIMEOUT", str(DEFAULT_JOB_TIMEOUT_SEC)))`；对比 `http_defaults._env_float` 有非法值回落 | 改成 `_env_int` 回落默认，与 HTTP 超时一致 |
| R4 | 低（可观测性） | 全量测试输出含 `aiosqlite … RuntimeError: Event loop is closed` 线程异常告警（`PytestUnhandledThreadExceptionWarning`） | 885 passed 的 warnings 段 | 属测试收尾未 await 关闭连接，建议加 `await engine.dispose()` 或过滤，避免掩盖真实线程错误 |
| R5 | 低 | `test_person_profiles.py:23` 的幂等守卫失效：用 `{r.path for r in app.routes}` 判断是否已挂载，但新版 FastAPI 用 `_IncludedRouter` 惰性挂载，`app.routes` 不再暴露嵌套 path → 守卫恒 False → 重复 include，触发 `Duplicate Operation ID get_person_profile…` 警告 | `pytest` 输出该 UserWarning；直接 `app.openapi()` 无重复（主 app 干净） | 测试内改为 `app.openapi()` 判断或直接依赖主 app；同时提醒：任何依赖 `app.routes` 反射的代码在新版 FastAPI 下都会失效（B1 类问题的温床） |
| R6 | 低 | 入口 chunk 6,143.84 kB（比 04 报告的 5.86 MB 又大，gzip 后仍 >1 MB） | `pnpm --filter desktop build` 输出 `index-XWdgrQhb.js 6,143.84 kB`；另有 `city-timezones 1,679.76 kB`、`ModelCanvas 1,723.03 kB` | 04-H 的性能结论仍成立且略恶化；建议把 city-timezones/ModelCanvas 做成按需 chunk |
| R7 | 低 | 源码态 `--check-infra` 解析到 `D:\Project\infra`（editable）；只有冻结包才证明 vendored | §3.7 两条输出对照 | 不要把源码态 `--check-infra` 当作"发布包正确"的证据；verify-release 必须用 `--backend-only` 跑冻结产物 |
| R8 | 信息 | `docs/requirements/*` 3 处 1 行口径改动未在实现者交付说明中声明 | §5 | 补入变更说明，避免文档改动来源不明 |

> **2026-12-12 追加（R7/R8 已修，不回改上表原始判定）**
>
> - **R7**：`apps/backend/run_server.py:_check_infra()` 增加 `editable` 字段与 `warnings`，stderr 显式告警「editable=true 只证明源码态可用，不能作为发布包证据」；判定先后为 PEP 610 `direct_url.json` 的 `dir_info.editable`、回退比较 `infra.__file__` 是否在解释器 `site-packages` 下；冻结包口径加严——`frozen` 且 infra 不在 `_MEIPASS` 下 → `ok:false`。
>   实测（本次）：源码态 `node apps/backend/run_server.py --check-infra | head -1` → `{"ok": true, "infra": "D:\\Project\\infra\\infra-core\\src\\infra\\__init__.py", "editable": true, "warnings": [...], "modules": {...5 个 true}, "errors": []}`（exit 0）；PyInstaller 重建后冻结产物 `apps/backend/dist/source-manager-backend/source-manager-backend.exe --check-infra` → `"editable": false`、`ok: true`、5 渠道 true。
> - **R8**：`docs/product/facts.md` 证据表补三行（F7 依赖锁定与安装口径 / 发布校验真实安装包 / `--check-infra` 判定口径）；`docs/requirements/README.md` 增「修复批注」（三处文案改动来源 + 代码已实现≠随包发布）；`by-area/metadata-and-scraping.md`、`by-type/comic.md` 的漫画刮削行补「infra 需随包、旧 0.4.4 包缺渠道」口径，并写明设置页不区分渠道可用性（残留风险）。
> - 验证：`pnpm preflight:ci` 通过（换行/提示词种子/backend.spec/SUBST 四项）；`python -m py_compile run_server.py` 通过。

---

## 8. 结论

- 本批 7 项修复（B1/B2/F3/F4/F6/F9/F7）**全部通过独立验收**，无阻塞项。
- 全量后端 885 passed（1 skipped）、前端四道门禁全绿、openapi 契约一致（17185 行）、导入相关组在当前完整工作树 122 passed —— t13 的"临时副本"保留意见可撤销。
- 唯一需要队长决策的是 **R1**（空 token 模式下 `Origin: null` 全放行）：这不是本批引入的缺陷，但它决定了 F4 的防护在生产之外的形态，建议在最终汇总里明确"生产有 token / 开发无门"的边界，并考虑加一条启动告警。
- 其余 7 条为低/信息级，建议排入下一批清理（R3 一行改动、R5 测试守卫、R6 包体、R2 快照轮转）。
- 本次未实跑：PyInstaller 重建、NSIS 安装冒烟、e2e、CI 实跑、Windows 临时目录清理实测（§6）。这几项属发布机/runner 动作，不构成本批验收失败，但发版前必须补跑一次完整 `verify-release`。
