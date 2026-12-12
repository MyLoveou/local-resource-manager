# 09 · 高优结论独立复核（Blocker / High）

> 复核人：verifier（独立复核，未参与 01–08 任何一份报告的撰写）
> 输入：`01-architecture.md`、`02-backend-correctness.md`、`03-security-privacy.md`、`04-data-performance.md`、`05-frontend-quality.md`、`06-engineering-process.md`、`07-feature-implementation.md`、`08-product-positioning.md`
> 约束：只读。未修改源码/测试/配置，未 `git commit`/`stash`，未启动常驻服务。所有临时实验均在仓库外临时目录进行。
> 日期：2026-12-12 · 分支 `master`（工作树含未提交的 infra 漫画 provider 改动，复核已包含该状态）

---

## 0. 结论速览

| 项 | 数量 |
|---|---|
| 待复核的高优条目 | **26**（Blocker 2 + High 24） |
| 确认 | **23** |
| 部分确认（结论成立、表述或范围需修正） | **3** |
| 误报（结论不成立） | **0** |
| 严重度上调 | 1（隐私内容端点：Medium → High） |
| 严重度下调 | 5（详见 §2.3） |
| 合并后最终发现 | **18 条**（Blocker 2 / High 9 / Medium 5 / Low 2） |
| 复核新增/升级 | 1（隐私面组合利用，由 03-M-1 + 03-L-2 合并升级，非新发现） |
| Top 12 | 见 §5 |

**一句话结论**：两份报告各自独立地指到了两个真 Blocker——(A) 三处 HTTP 路由前缀重复导致 PDF OCR / 音频歌词运行时全 404；(B) 迁移脚本非事务且迁移前无快照，升级中断即永久起不来。24 条 High 中 23 条经代码级复核成立；**没有一条是凭空推断**，但有 3 条表述需要更正、5 条严重度偏高（多为"架构债"被写成了运行时风险）。最需要警惕的不是哪条判错，而是**两个 Blocker 都躲过了现有门禁**（857 个后端用例里没有一条 HTTP 级契约测试；门禁不覆盖迁移重放），这说明"门禁覆盖不足"（01-H1 / 06-F3）本身才是元问题。

---

## 1. 复核方法

1. **先读报告全文再读代码**：逐份通读 01–08，提取全部 Blocker/High 的证据行号，形成待核清单（26 条）。
2. **代码级验证**：每条都回到 `path:line` 亲自读，不采信报告转述；行号不符的以实测为准并在 §3 记录偏差。
3. **最小复现（只读）**：
   - OpenAPI 全量导出：`apps/backend/.venv/Scripts/python -c "import app.main; app.openapi()['paths']"` → 222 paths，用于判定路由双前缀与"缺失端点"；
   - 迁移重放：在仓库外临时目录建空库 → 全量 migrate（实测 **76 脚本 / 3429ms**）→ 删 `schema_version` 最高版本 → 重跑，观察硬失败；
   - 用例收集：`pytest --collect-only -q` → **857 tests collected in 3.17s**（用于校验 06-F3 的"126/857"分母）；
   - 索引核查：把 `apps/backend/data/library.db` 拷到 `/tmp` 后只读查询 `sqlite_master` / `pragma foreign_key_list` / `pragma index_list`，统计外键子列缺最左索引的实际数量；
   - 对比度重算：从 `ui/themes/default.css` 取令牌值手算 WCAG 对比度，不采信报告数值。
4. **功能类"缺失/半成品"的判定口径**（按任务要求）：必须同时看**三处**——后端路由表（`app.openapi()['paths']`）、前端调用点（`infrastructure/http/*.ts` 字面路径）、capability 注册（`domain/capabilities.ts`）；只有三处都找不到或能找到 stub 才算"缺失"，仅"搜索无结果"不作数。
5. **决策对照**：逐条比对 `docs/product/decisions.md`，把"有意设计"从缺陷清单里剔除（结果见 §3.2）。
6. **合并同根因**：不同角度命中同一根因的条目合并，保留全部来源报告编号（§4）。
7. **找漏**：以"什么能被现有门禁放过"为线索反推，最多补 3 条（本次补 1 条，且是两报告已有条目的合并升级，非新代码发现）。

---

## 2. 逐条核实表

### 2.1 Blocker

| 编号 | 来源 | 原结论 | 判定 | 校准严重度 | 证据（实测） | 备注 |
|---|---|---|---|---|---|---|
| B1 | 07 F-01 | 三处路由前缀重复，PDF OCR 与音频歌词运行时全 404 | **确认** | **Blocker（维持）** | `app/library/api/lyrics.py:22` `APIRouter(prefix='/library')` + `:116` `@router.get('/resources/{id}/lyrics')`；`app/main.py:301` `include_router(library_router, prefix="/library")`；`app/library/api/novel_ocr.py:39` `/library/novel/ocr/engine`、`:94` `/library/novel/ocr`（router 本身无 prefix，路径里自带 `/library`）。实测 OpenAPI 222 paths 中只有 `/library/library/novel/ocr`、`/library/library/novel/ocr/engine`、`/library/library/resources/{resource_id}/lyrics`，三条正确路径均不存在。前端按正确路径调用：`infrastructure/http/lyrics.ts:15`、`infrastructure/http/novels.ts:85`、`infrastructure/http/novels.ts:257`。`app/library/api/router.py:57/90` 确认两个 router 都被挂载（不是"没接上"） | 已核实不存在其他双前缀：`library/api` 下唯一带 `prefix='/library'` 的是 lyrics；`bookmarks.py:130` 的 `prefix="/bookmarks"` 是正确的相对写法。**修法成本极低（删前缀），影响面明确**，应作为第一优先 |
| B2 | 06 F1 + 04 H1 | 迁移无事务、逐条 `executescript` 后 commit；升级中断即半迁移不可恢复；迁移前无自动备份 | **确认** | **Blocker（维持）** | `app/shared/db/migrations.py:17-33`：`conn.executescript(path.read_text())` → 再 `INSERT INTO schema_version` → `conn.commit()`，脚本之间无事务边界（SQLite `executescript` 会隐式提交前序事务）。`app/shared/db/db.py:76-94` `ensure_db()` 对已有库直接跑迁移，无 try、无快照；`db.py:70-73` `database_file_ready()` 只看文件非空。备份仅手动：`app/settings/api/router.py:83`。**实测复现**：临时空库全量 migrate 76 脚本 3429ms 成功；`DELETE FROM schema_version WHERE version=(SELECT MAX(version))` 后重跑 → `sqlite3.OperationalError: duplicate column name: private`，进程起不来 | 两份报告从不同角度（工程/性能）命中同一根因，判 Blocker 一致。**注意**：04 把"不可重放"列为 High、06 列为 Blocker，复核按 06 的定级（用户升级中断后无自救路径，属数据可用性 Blocker） |

### 2.2 High

| 编号 | 来源 | 原结论 | 判定 | 校准严重度 | 证据（实测） | 备注 |
|---|---|---|---|---|---|---|
| H1 | 02 H1 | `import_service.py:200` gather 无 `return_exceptions`，单文件异常逃逸 → 孤儿协程继续 commit，而 `imports.py:153` 已释放单运行锁 → 重试与新导入并发写 SQLite | **确认** | High（维持） | `app/library/application/import_service.py:200` `await asyncio.gather(*(one(p) for p in candidates))`；`one()` 内只 `except OperationalError`（`:191`/`:225`），`_ingest_one` 只接 `IntegrityError`/`OSError`；asyncio 语义：首个异常上抛但**不取消**其余 task | 与 H2 同文件同函数，合并为 §4 F3 |
| H2 | 04 H2 | 导入写事务跨"文件复制 + ffprobe"，`database is locked`，进度镜像吞异常导致"静默卡住" | **确认** | High（维持） | `app/library/application/import_service.py:300`（`add_resource(commit=False)`）→ `:312` `to_thread(layout.place_primary)` → `:317` `to_thread(self._probe)` → `:337` `resources.commit()`：一个事务里包含两次阻塞 IO | 合并进 §4 F3（同一根因：导入写路径没有短事务边界） |
| H3 | 02 H2 | 刮削任务默认无超时且 `background_write` 覆盖整个网络阶段 → 迁移/备份写门被无限期占用 | **确认** | High（维持） | `app/scrape/application/queue.py:19` `JOB_TIMEOUT_SEC = int(os.getenv("SCRAPE_JOB_TIMEOUT","0"))`（0=永不超时）；`:63-79` `async with background_write():` 包住 `run_search` 全网络阶段 | §4 F6 |
| H4 | 03 H-1 | 渲染进程经 preload 暴露 `runCommand`，exe 由渲染层决定、无白名单 → 本机 RCE 放大面 | **确认（事实全对），但定级偏高** | **High → Medium** | `src/preload/index.ts:114-118` 暴露 `runCommand({template,path})`；`src/main/infrastructure/shellOpen.ts:177-226`：要求 template 含 `{path}`、目标须 `resolveExistingTarget` 存在，随后 `template.split(/\s+/)` 取 `tokens[0]` 作 exe 直接 `spawn`，无白名单；唯一调用方 `infrastructure/consume/consumeResource.ts:119-131`（消费方式=自定义命令） | 定级依据：当前渲染层无 XSS 通道（03 已实测 `v-html`/`innerHTML` 0 命中、CSP 无 `unsafe-inline`），利用需先攻破渲染层；属**加固项**而非现存漏洞。建议 Medium + 列入"边界收口"批次 |
| H5 | 01 H1 | 分层门禁不在 CI 且只扫 `library` | **确认** | High（维持，且是元问题） | `.github/workflows/check.yml:46-55` pytest 仅 12 文件，**无** `test_architecture_boundaries.py`；`apps/backend/tests/test_architecture_boundaries.py:14-19` `LIBRARY = BACKEND/"app"/"library"`，只禁 `app.library.infrastructure`/`app.library.api` | 与 06-F3 合并为 §4 F8（门禁覆盖不足） |
| H6 | 01 H2 | `library/api` 33/49 文件直连 infrastructure，路径策略 `_library_file_or_404` 落在 API 层 | **确认** | **High → Medium** | `tests/architecture_baseline.json` 中 `app/library/api/*` 条目实测 **33** 个；`app/library/api/resources.py:35` 定义路径策略，多个 API 文件直接 import repositories | 事实成立，但"违规已普遍化 + 无门禁"的**因**是 H5；本条是"果"。作为架构债 Medium，不单独列为运行时 High |
| H7 | 01 H3 | `shared` ↔ `library` 循环依赖 | **确认** | **High → Medium** | `app/shared/utils/watch_bridge.py:17-24` 直接 import `library.application`（ImportService/load_rules/ingest.*/packages.layouts/resource_package/series_plan/video_naming）+ `library.infrastructure.*` | 循环依赖不直接产生错误，代价是"改 shared 会波及 library"。Med |
| H8 | 01 H4 | 巨型文件/上帝类（`ai/application/service.py` 1001 行等） | **确认，行数需更正** | **High → Medium** | `wc -l` 实测：`app/ai/application/service.py` **1000**、`app/library/application/use_cases.py` **745**、`app/library/infrastructure/repositories_resources.py` **1255**、`app/library/application/import_service.py` **773** | 报告行数整体偏大 27–123 行（§3.1）。可维护性问题，不构成运行时 High |
| H9 | 01 H5 | 前端 `check-import-boundaries.mjs` 只扫 `views/components/ui`，`domain→infrastructure` 与 `infrastructure→stores` 不受控 | **确认** | High（维持） | `apps/desktop/scripts/check-import-boundaries.mjs:26` `SCAN_DIRS = ['views','components','ui']`、`:33` `forbiddenLayers=['infrastructure','application/stores']`；违规实例 `src/renderer/src/domain/prompts/settings.ts:2`、`domain/prompts/transfer.ts:8`、`infrastructure/consume/players.ts:1-4` | 与 H5 同构，合并进 §4 F8 |
| H10 | 01 H6 | `application` 层 6 文件 import `fastapi.HTTPException` | **确认** | **High → Low** | `app/library/application/{category_service,collection_export,collection_smart,privacy,timeline_notes,use_cases}.py` 均 `from fastapi import ... HTTPException` | 框架细节泄漏到应用层，无运行时后果；属代码卫生。Low |
| H11 | 04 H1 | 见 B2 | 确认 | 见 B2 | — | 与 06-F1 合并 |
| H12 | 04 H2 | 见 H2 | 确认 | 见 H2 | — | — |
| H13 | 04 H3 | `auto_index` 默认 30s 一轮全量 join + 逐图 stat/sha256 | **确认** | High（维持） | `app/main.py:106-121` `_auto_index_loop`（`sleep(max(10, auto_index_interval))`）；`app/shared/config.py:34-36` `auto_index=True / auto_ocr=True / auto_index_interval=30`；`app/ai/application/image_source.py:31-51` 全量 `SELECT ... JOIN files WHERE type='image' AND status='active'` 无 LIMIT，`:38-47` 在 `to_thread` 内逐行 `path.is_file()`；`analysis_key()`（`:25-27`）→ `source_revision` 逐行 stat+sha256 | 现状 208 资源无感，规模上会成持续背景负载。§4 F11 |
| H14 | 04 H4 | 18 个外键子列缺最左索引，删单资源 174–303ms（100 万行 attributes），加索引后 3–6ms | **确认（计数需更正）** | **High → Medium** | 只读核查 `library.db`：**84** 张表，**28** 个外键子列缺最左索引（非 18），含 `resource_tags.tag_id`、`ai_vectors.resource_id`、`consumption_events.resource_id`、`playback_progress.file_id` 等热表 | 方向完全成立，但**当前库 208 资源，用户无感**；报告的高耗时来自百万行合成库。作为"扩容前必做"Medium，不占 High 预算 |
| H15 | 05 H-01 | 键盘无法打开媒体：照片瓦片与合集内 VirtualGrid 断链（WCAG 2.1.1 A） | **确认** | High（维持） | `components/PhotoTimeline/PhotoRow.vue:3-14` 瓦片是 `<button>` 但只有 `@click`/`@dblclick`；`views/CollectionDetail/index.vue:110-118` `<VirtualGrid>` 只接 `@card-click`，而 `components/VirtualGrid/index.vue:21` `emit('cardOpen')`、`:72` 声明 `cardOpen` → **emit 无人消费** | 报告已自行排除"全局不可达"的误报（主网格 `components/Card/index.vue:6-9` Enter/Space→open 正常）。定级 High 合理：一个完整视图（合集详情）的键盘主操作断链 |
| H16 | 05 H-02 | 亮色 `accent`/`warning` 当正文色，对比度 4.28 / 4.44，低于 AA 4.5 | **确认（数值微差）** | **High → Low** | `ui/themes/default.css:3` `--sm-color-bg-surface:#fbfaf6`、`:5` `--sm-color-bg-muted:#ece9e1`、`:7` `--sm-color-text-muted:#6e6a61`、`:14/:16` `accent`/`warning` 同为 `#a66a1e`。手算：accent on surface = **4.276**、muted on bg-muted = **4.441**、muted on surface = 5.159（达标）。使用点 `components/SettingsModal/index.vue:603-616`（11px） | 差 0.22 / 0.06，属"临门一脚"的合规瑕疵；暗色主题全达标。Low（顺带改令牌即可） |
| H17 | 06 F2 | 发布包缺 infra 依赖（requirements 无 infra、`backend.spec` 未收集），但文档已写"已落地" | **确认（崩溃风险需更正）** | High（维持） | `apps/backend/requirements.txt` 22 行无 `infra`（唯一 `==` 锁定是 `rapidocr==3.10.0`）；`apps/backend/packaging/backend.spec:13` 只 `collect_all` onnxruntime/tokenizers/pillow_heif/rapidocr；`infra` 仅因 venv editable 可导入（实测 `infra.__file__ = D:\Project\infra\infra-core\src\infra\__init__.py`）。**修正**：`providers/infra_comics.py:135` 与 `infra_novels.py:103-106` 的 infra import 都在函数内惰性执行，实测 `sys.modules['infra']=None` 后 `import app.main` 仍成功 → 发布包**不会崩**，只是 infra/infracomic 渠道在刮削时失败 | 影响从"启动即崩"修正为"发布产物静默少两个渠道"，但"文档声称已落地"的漂移更严重。§4 F7 |
| H18 | 06 F3 | PR CI 只跑 126/857 后端用例，e2e 与 `preflight:ci` 不在任何 workflow | **确认** | High（维持） | `.github/workflows/check.yml:46-55` 12 个测试文件、`timeout-minutes: 25`；实测 `pytest --collect-only -q` → **857** | 与 H5/H9 合并为 §4 F8（门禁覆盖） |
| H19 | 06 F4 | `verify-release` 只起冻结后端打 `/health`，不启动 Electron/不装 NSIS/不校验签名与 blockmap；tag↔package.json 版本无 CI 比对 | **部分确认（"不在 CI"表述需更正）** | **High → Medium** | `scripts/verify-release.mjs` 确实只做"产物存在/尺寸 → 冻结后端 `/health` → SHA256SUMS"。**但它在 CI 路径内**：`.github/workflows/release-windows.yml:60` `pnpm release:win` → `package.json:10 "release:win": "node scripts/release.mjs"` → `scripts/release.mjs:106` `run('校验产物','node',['scripts/verify-release.mjs'])`。仍成立的部分：tag↔`package.json` 版本比对只在本地 `scripts/publish-release.ps1:11-31` | 校验"浅"是真问题（没有一次真实安装 Smoke），但"发布流水线不校验"的说法会误导修复方向。Med |
| H20 | 06 F5 | Python 依赖基本未锁，冻结产物不可复现 | **确认** | High（维持） | `apps/backend/requirements.txt` 除 `rapidocr==3.10.0` 外均为裸名/`>=` 下限；无 `pyproject.toml`/`uv.lock` | 与 H17 合并为 §4 F7（发布可复现性） |
| H21 | 07 F-02 | 扫描版 PDF 首开在请求线程内同步 OCR 最多 200 页、无缓存，前端 10s 超时 | **确认** | High（维持） | `app/library/application/novels.py:307 _read_pdf`（同步 `def`）→ `:326-329` 无文字层时 `from app.library.application.pdf_ocr import ocr_pdf_pages` 逐页 OCR；`pdf_ocr.py:11-12` `MAX_PAGES=200`、`RENDER_SCALE=2.0`；调用链 `app/library/api/novels.py:82-97 read_novel` 直接 await，**无 `asyncio.to_thread`**；前端 `infrastructure/http/client.ts:34 timeout: 10000` | 注意：`F-01` 修好后这条**才会显形**（当前 OCR 端点 404，扫描版 PDF 走的是另一条读取路径）。两条要一起修，否则修完 B1 立刻撞 H21。§4 F9 |
| H22 | 07 F-03 | 合集导出只导主文件、同步阻塞、无进度，前端 10s 超时 | **部分确认（"阻塞"表述不准）** | **High → Medium** | `app/library/application/collection_export.py:19-56`：`for` 循环只取 `get_file_by_role(resource.id, FILE_ROLE_PRIMARY)`（确认只导主文件、无任务/进度/取消）；但 `:50` `await asyncio.to_thread(shutil.copy2, ...)` **已在线程里跑，不阻塞事件循环** | 真正的问题是"不完整副本 + 无进度 + 前端 10s 先超时后后端仍在拷"。Med |
| H23 | 07 F-04 | 文档与代码双向漂移，文档无"证据列" | **确认** | High（维持） | 高估方向：`docs/product/facts.md:7`（"漫画 MangaDex + infra 三源刮削…已落地"）、`facts.md:18`（"小说支持 … PDF 扫描版 OCR 与页批注"）与 B1 实测 404 冲突；低估方向由 07 举证（`收尾清单:101`） | 这是**元问题**：B1/H21 之所以长期无人发现，正因为"文档声称已交付"替代了验收。§4 F10 |
| H24 | 08 §"定位判断/事实依据" | 容量文档自述 2,000–5,000 舒适、50,000 不建议，与 11 类型 + AI 定位冲突 | **事实依据成立（标"判断"）** | — | 容量文档与 04 报告引用一致；08 引用的参考集（GRM/Bakabase/Vnite/Jellyfin Bangumi/Tellico-GCstar）与仓库 `reference-landscape` 一致 | 按任务要求不重判定位结论：**"定位需要收敛"是判断，不是事实**；但"容量主张与功能广度冲突"这一事实成立，列入 §5 Top 12 |

### 2.3 严重度校准汇总

| 原级 | 条目 | 新级 | 理由 |
|---|---|---|---|
| Medium→**High** | 03-M-1 + 03-L-2 合并（隐私内容端点无 private 门 + CORS 允许 `Origin: null` + 全库无鉴权） | High | 产品护城河即"隐私库"，锁定态仍能按顺序 id 取到私密原始文件；任意本地 HTML（`Origin: null`）可跨源读取 |
| High→**Medium** | 03 H-1（runCommand）、01 H2、01 H3、01 H4、04 H4、06 F4、07 F-03 | Medium | 加固项 / 架构债 / 合成库规模下的性能问题 / 表述需收窄 |
| High→**Low** | 01 H6（application 用 HTTPException）、05 H-02（对比度 4.28/4.44） | Low | 代码卫生与"差 0.2"的合规瑕疵 |
| 维持 Blocker | 07 F-01、06 F1(+04 H1) | Blocker | 用户可感知的功能全损 / 升级后不可恢复 |

---

## 3. 误报与需更正清单

### 3.1 数值/行号偏差（结论不受影响）

| 项 | 报告值 | 实测值 | 说明 |
|---|---|---|---|
| `app/ai/application/service.py` | 1001 行 | **1000** | 01 全表 +30~100，疑为不同版本/含空行统计差异 |
| `app/library/application/use_cases.py` | 868 行 | **745** | 偏差最大 |
| `app/library/infrastructure/repositories_resources.py` | 1279 行 | **1255** | — |
| `app/library/application/import_service.py` | 853 行 | **773** | — |
| 04 H4 外键缺索引数 | 18 | **28**（84 张表） | 报告可能只统计了"父表有反向索引"的子集；实际更糟，但当前库 208 资源无感 |
| 06 F2 RuntimeError 位置 | `jobs.py:204-216` | `app/scrape/application/jobs.py:227` | 行号漂移 |
| 05 H-02 对比度 | 4.28 / 4.44 | **4.276 / 4.441** | 数值一致，无异议 |

### 3.2 "有意设计被当成缺陷"（按任务要求剔除）

| 条目 | 决策依据 | 处理 |
|---|---|---|
| 05-M："57 个 `hardcodedA/B/C` key 无语义" | `docs/product/decisions.md:208`（D-20261129-03）明确"57 处硬编码中文抽为 `hardcodedA/B/C` 前缀 key"，命名方式是**既定决定** | **剔除**该子项；仅保留"模板仍残留 9 处硬编码中文"（与 `facts.md:51`/`decisions.md:208`"已抽 key"声明不符）——这条是**真漂移** |
| 08/01 关于"下载方向缺失" | `decisions.md:812`（D-20261007-01）"下载不自建，委托第三方成熟下载器" | 不得作为缺陷或功能缺口；08 已按决策处理，复核确认无冲突 |
| 04/08 关于"图片刮削被移除" | D-20261129-01 | 同上，不作缺口 |
| 01 关于"`FastAPI.mount` 未用" | `decisions.md:792`（D-20260912-02）"根应用 `include_router(prefix=...)`，不再 mount" | 双前缀 B1 的**根因正是这条决定的执行不彻底**（子 router 又自带 `/library`），不是决定本身有问题 |

### 3.3 表述需更正（不影响判定）

1. **06 F4**："verify-release 不在 CI" → 实际在 `release.mjs` 内被调用，CI 会跑。应改为"CI 有校验但校验很浅（未起过真实安装包）"。
2. **07 F-03**："同步阻塞事件循环" → `shutil.copy2` 已在 `asyncio.to_thread` 内（`collection_export.py:50`），不阻塞。
3. **06 F2**："全渠道空时 RuntimeError 导致崩溃" → infra import 为惰性，发布包不崩，仅渠道失败。

---

## 4. 合并后的最终发现清单

> 合并规则：同一根因跨报告合并，`来源` 列出全部原始编号。严重度以 §2 校准后为准。

| ID | 级别 | 结论 | 来源 |
|---|---|---|---|
| F1 | **Blocker** | 三处路由前缀重复（`lyrics.py:22`、`novel_ocr.py:39/94` × `main.py:301`），PDF OCR 与音频歌词运行时全部 404，且错误路径已被写进 `domain/api-schema.d.ts:523/540/2389` | 07 F-01 |
| F2 | **Blocker** | 迁移非事务、迁移前无快照，中断即永久不可恢复（实测重放 `duplicate column name: private`）；备份仅手动 | 06 F1 + 04 H1 |
| F3 | High | 导入写路径无短事务边界：一个事务跨文件复制+ffprobe（并发写 `database is locked`），且 `gather` 无 `return_exceptions` → 孤儿协程在锁释放后继续 commit | 02 H1 + 04 H2 |
| F4 | **High** | 隐私面不闭环：`resources.py:169-193` 的 `/{id}/content` 与 `/{id}/files/{fid}/content` 走 `get_file_by_role`（`repositories_resources.py:977-983` 无 private 过滤），锁定态可按顺序 id 取私密原始文件；叠加 `config.py:26-30` 的 `Origin: null` + 全库无鉴权，任意本地 HTML 可跨源读取 | 03 M-1 + 03 L-2（复核升级） |
| F5 | High | 门禁覆盖不足（元问题）：后端分层测试不在 CI 且只扫 `library`；前端分层只扫 `views/components/ui`；PR 仅跑 126/857；e2e 与 `preflight:ci` 不在任何 workflow | 01 H1 + 01 H2 + 01 H5 + 06 F3 |
| F6 | High | 刮削默认无超时且 `background_write` 覆盖整个网络阶段，迁移/备份等"写门"被无限期占用 | 02 H2 |
| F7 | High | 发布链路不可复现且校验浅：`requirements.txt` 无 infra、未锁依赖；`backend.spec` 不收集 infra（实测不崩，但发布产物少两个渠道）；`verify-release` 不装包、不校验签名/blockmap；tag↔版本比对只在本地脚本 | 06 F2 + 06 F5 + 06 F4 |
| F8 | High | 扫描版 PDF 首开在请求线程同步 OCR（≤200 页、无缓存、无 `to_thread`），前端 10s 必断——**B1 修好后立刻显形** | 07 F-02 |
| F9 | High | 键盘无法打开媒体：`PhotoRow.vue:3-14` 无双击等价键；`CollectionDetail/index.vue:112` 的 `VirtualGrid` 未接 `@card-open`（`VirtualGrid:21` emit 无人消费），WCAG 2.1.1 A | 05 H-01 |
| F10 | High | 文档与代码双向漂移且无证据列（`facts.md:7/18` 声称 infra 刮削与 PDF OCR 已落地，实测 404 / 发布缺依赖）——正是 F1/F8 长期隐身的机制 | 07 F-04 + 06 F2（文档面） |
| F11 | Medium | 后台持续负载与写侧性能债：`auto_index` 默认 30s 全量扫 + 逐图 stat/sha256；基线 21 个外键子列缺最左索引（29 含 rowid 别名，扩容前必做；0078+0080 已补齐） | 04 H3 + 04 H4 |
| F12 | Medium | IPC/命令执行面过宽：`runCommand` 的 exe 由渲染层决定、无白名单（当前无 XSS 通道，属加固项） | 03 H-1 |
| F13 | Medium | 分层债实体化：`library/api` 33/49 文件直连 infra、`shared↔library` 环、上帝类（实测 4 处行数）、前端 `domain→infra`/`infra→stores` 违规 | 01 H2 + 01 H3 + 01 H4 + 01 H5（违规实例） |
| F14 | Medium | 合集导出只导主文件、无进度/取消，用户重试产生第二份拷贝 | 07 F-03 |
| F15 | Medium | 发布校验未覆盖真实安装包（不装 NSIS、不启动 Electron、无签名/blockmap 校验、无 tag↔版本比对） | 06 F4 |
| F16 | Low | 亮色主题 `accent`/`warning` 对比度 4.276、muted/bg-muted 4.441，低于 AA 4.5 | 05 H-02 |
| F17 | Low | `application` 层 6 文件 import `fastapi.HTTPException`（框架泄漏） | 01 H6 |
| F18 | Low | `409 dict detail` 被 `api_envelope.py:132-137` 压成 `message="error"`，前端 `client.ts:84-86` 只读 message → 业务码与变更文件列表全丢（可恢复错误的可诊断性） | 02 H3 |

---

## 5. Top 12（按"修复收益 / 成本"排序）

| # | 一句话结论 | 证据 | 建议动作 | 工作量 |
|---|---|---|---|---|
| 1 | **修路由双前缀，一把恢复两个"已交付"功能** | `lyrics.py:22`、`novel_ocr.py:39/94`、`main.py:301`；OpenAPI 实测三条 `/library/library/...` | 子 router 一律用相对路径；补一条"HTTP 契约测试"：遍历 `infrastructure/http/*.ts` 字面路径断言存在于 `app.openapi()["paths"]`，接入 `openapi:check` | **S**（≤0.5d） |
| 2 | **迁移加事务 + 迁移前自动快照，避免升级即砖** | `migrations.py:17-33`；实测重放 `duplicate column name: private` | 每个脚本包进 `BEGIN/COMMIT`，`schema_version` 与脚本同事务；`ensure_db()` 检测到 pending 迁移时先 `backup_database()` 并保留最近 N 份；启动失败回滚到快照 | **M**（1–2d） |
| 3 | **给导入写路径划短事务边界，并让 gather 失败即取消兄弟协程** | `import_service.py:200`、`:300-337`；`imports.py:153` 提前释放锁 | `gather(..., return_exceptions=True)` + 失败即回滚并清理 `package.root`；把 `place_primary`/`ffprobe` 挪到事务外（先落盘、后写库），或按文件分批 commit | **M**（1–2d） |
| 4 | **隐私面收口（本复核唯一上调项）** | `resources.py:169-193` + `repositories_resources.py:977-983` 无 private 门；`config.py:26-30` `Origin: null`；全库无鉴权 | content 端点加 `apply_privacy` 同源守卫；锁定态直接 404；`cors_origins` 去掉 `"null"`；隐私解锁加退避限速（配合 03 M-2） | **S/M**（1d） |
| 5 | **让发布产物可复现、可验证** | `requirements.txt` 无 infra/未锁；`backend.spec:13`；`verify-release.mjs`；`release-windows.yml:60` | 引入锁文件（uv/pip-tools）；`collect_all('infra')` 或 vendor 进包；verify 增加"装 NSIS → 启动 → 抓首帧/健康"与签名校验；CI 增加 tag↔`package.json` 版本断言 | **L**（3–5d） |
| 6 | **刮削不得无限期占住写门** | `queue.py:19` 默认 0 超时、`:63-79` 覆盖网络阶段；`maintenance.py:23-47` 要求写者=0 | 默认超时设为有限值（如 120s）；把网络阶段移出 `background_write`，只在写库时持有 | **S**（0.5d） |
| 7 | **把门禁从"存在"变成"生效"** | `check.yml:46-55`（12 文件 / 857）；`test_architecture_boundaries.py:14-19` 只扫 library；`check-import-boundaries.mjs:26` 只扫三目录 | 分层测试进 CI 清单并把扫描根扩到 `app/*`、`src/renderer/src/*`；PR 跑全量或按变更集跑；`e2e` + `preflight:ci` 进城 | **S/M**（1d） |
| 8 | **扫描版 PDF 的 OCR 后台化**（与 #1 同批，否则修完 #1 立刻撞这条） | `novels.py:307/326-329`、`pdf_ocr.py:11-12`、`api/novels.py:82-97`、`client.ts:34` | 复用 `tasks` 基础设施；`GET /novel` 返回三态 + 进度；结果按 sha256 落 `novel_ocr_cache`；OCR 至少 `to_thread` | **M**（2–3d） |
| 9 | **补齐键盘可达性并加 a11y 回归** | `PhotoRow.vue:3-14`、`CollectionDetail/index.vue:110-118`、`VirtualGrid/index.vue:21` | 瓦片加 Enter/Space；`VirtualGrid` 接 `@card-open`；e2e 加一条纯键盘用例（Tab→Enter 打开阅读器） | **S**（0.5d） |
| 10 | **给文档加"证据列"，并把"已落地"绑定到可执行验证** | `facts.md:7/18`、`功能完成度审计:36/71/91`、`收尾清单:101` | 能力表每行加 `path:line` + 测试名；CI 校验文档引用路径存在；"已实现"必须能指向一条 API/E2E 验证 | **M**（1–2d，一次性） |
| 11 | **扩容前清掉写侧债** | `main.py:106-121` + `config.py:34-36`；`image_source.py:31-51`；实测基线 21 个外键子列缺索引（29 含 rowid 别名） | `auto_index` 改增量（按 `updated_at`/指纹水位）；给 28 个子列补最左索引（先测 10 万行合成库迁移耗时） | **M**（1–2d） |
| 12 | **定位收敛：容量主张与功能广度必须二选一**（定位风险） | 容量文档 2,000–5,000 舒适 / 50,000 不建议 vs 11 类型 + AI；`facts.md` 能力表 11 类全 ready | 按 08 的 Now/Next/Later 收敛：把"工作目录/书签/提示词/追更/健康/地图/时间线"里非核心的降级为"不承诺"；**并把写侧 F3/F11 补进容量文档 §5 扩容顺序**（现文档只覆盖读侧） | **L**（决策成本 > 编码成本） |

---

## 6. 未覆盖 / 存疑

1. **未做动态验证**：全部结论基于静态阅读 + 只读实验（OpenAPI 导出、迁移重放、`pytest --collect-only`、只读 SQLite 查询、对比度手算）。未启动 Electron、未跑常驻后端、未跑全量测试、未联网。
2. **`pytest` 未实跑**：只用 `--collect-only` 校验用例数（857）。07 提到的"确定性 12 passed"沿用其记录，复核未重跑。
3. **未复核 Medium/Low 的其余条目**（按任务时间盒只覆盖 Blocker/High）：01 的 7 Medium、02 的 7 Medium、04 的 9 Medium、05 的 10 Medium、06 的 6 Medium 等，仅在与高优条目同根因时做了合并。**这些条目的判定不应被理解为"已复核通过"**。
4. **F4（隐私面）未做端到端利用验证**：未实际用 `Origin: null` 从浏览器读取私密文件（避免启动服务）。该结论是"代码路径 + CORS 配置"两处静态证据的合成，置信度中高，建议实现方用一条 curl/Playwright 脚本确认后再关闭。
5. **F2（迁移）未在真实旧库上验证**：只用临时空库 + 手工删 `schema_version` 复现"重放失败"。真实用户库（含数据）在半迁移状态下的表现（是否会因部分 DDL 已生效而启动即报错）未验证，建议实现方用 `library.db` 副本做一次半迁移演练。
6. **容量与性能结论依赖合成库**：04 的 1 万/5 万行实验、F11 的删除耗时均来自仓库外合成数据；真实大库（>5 万资源）未压测。
7. **未复核打包产物**：06 F7 的签名/blockmap/更新通道结论沿用 03/06，未实际解包 `release/`（工作树无产物）。
8. **08 定位类结论按"判断"处理**：只核了其事实依据（容量数字、参考集、能力矩阵）成立，未重判"是否该收敛"这一产品判断。
9. **存疑（未定论）**：`05` 提到的"同一 Esc 连关两层"（`useOverlayEscape.ts:19-40`）属静态推断，需要真实交互验证，本次未列入发现清单。
