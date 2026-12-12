# 04 · 数据层与性能审查

- 审查对象：`D:\Project\资源管理器`（后端 SQLite + SQLAlchemy 2.0 async；前端 Vue 3 虚拟网格/图片列表）
- 审查日期：2026-12-12
- 审查员：data-perf-auditor（AgentTeams 成员）
- 审查性质：只读审查。未修改任何源码/测试/配置，未 commit/stash，未跑全量测试，未启动常驻服务；现有库只做**副本**读取（未对 `apps/backend/data/library.db` 写入）
- 结论摘要：Blocker 0 / **High 4** / Medium 9 / Low 6。后端查询路径在 50k 资源下仍可接受（首屏 6.6ms、深页 279ms、搜索 101ms），**真正的风险集中在写入侧与常驻后台**：导入写事务跨越文件复制与 ffprobe（并发写 5.5s 后硬失败）、迁移不可重放且无迁移前自动备份、30s 一轮的全量扫描 + 逐文件 stat、21 个外键子列缺最左索引（0078 补 16 + 0080 补 5，级联删除慢 ~50×）。

---

## 1. 范围与方法

### 1.1 范围

| 维度 | 覆盖 |
|---|---|
| Schema/迁移 | `apps/backend/app/shared/db/{db,migrations,base}.py`、`app/shared/db/migrations/*.sql`（76 个）、`app/settings/application/{service,restore,relocate}.py` 的备份/恢复/迁移交互 |
| PRAGMA/连接 | `db.py:25-33`（`journal_mode=WAL`、`foreign_keys=ON`、`busy_timeout=5000`、`synchronous=NORMAL`、`cache_size=-8000`）；AsyncEngine 未设 `pool_size`（aiosqlite 走 `AsyncAdaptedQueuePool` 默认 5+10） |
| 查询 | `app/library/application/use_cases.py`（`list_page`）、`app/library/infrastructure/{repositories_resources,repositories_people,repositories_collections,resource_query,privacy_gate}.py`、`app/shared/tasks.py`、`app/ai/application/{image_source,image_actions}.py`、`app/scrape/{application/queue.py,infrastructure/repo.py}` |
| 后端性能 | `app/main.py`（`_auto_index_loop`/`_prune_ai_failures`）、`app/shared/maintenance.py`、`app/library/application/import_service.py`、`app/library/api/imports.py` |
| 前端性能 | `renderer/src/domain/gridWindow.ts`、`components/{JustifiedMediaGrid,PhotoTimeline/PhotoRow,PhotoMap,ResourceBrowser,BrowseControls}`、`hooks/{useResourcePage,useWatchAutoRefresh}`、`infrastructure/http/{resources,mediaUrl,client}.ts`、`router/route.ts`、`main/index.ts`（Electron 启动时序）、`out/renderer/assets/*`（既有产物，未重新构建） |
| 容量一致性 | `docs/product/容量与性能.md` 与实现逐条抽查 |

### 1.2 方法

1. **静态读码**：按"API → use case → 仓储 → SQL"倒查列表/搜索/聚合路径；按"生命周期钩子 → 后台任务 → 仓储"倒查写入路径。
2. **真实库只读测量**：把 `apps/backend/data/library.db`（5,824,512 B）复制到系统临时目录，以 `mode=ro` 打开（`PRAGMA journal_mode=query→wal`、`synchronous=2`、`page_size=4096`、`freelist=115`），统计行数/体积。
3. **隔离实验库**（`D:\tmp\*.db`，仓库外，全部用完即弃）：用 `migrate()` 建空库 → 灌 1 万/5 万合成资源（`resources`+`files`+`categories`/`resource_categories` 隐私分类）→ `ANALYZE` → 计时。
4. **迁移实验**：空库全量迁移计时、二次迁移（幂等路径）、"脚本已执行但版本未记录"的崩溃重放。
5. **锁实验**：WAL + `busy_timeout=5000` 下，一个连接未提交 INSERT 时，另一连接的写/读行为。
6. **级联删除实验**：在 5 万资源副本上灌 100 万行 `ai_index_version_attributes`（20 属性/资源），分别在有/无 `resource_id` 索引下计时删除单个资源。
7. **前端量化**：用 Node 22 `vm.SourceTextModule` 测入口 chunk 的 parse+compile；用 `node` 直接跑 `city-timezones` 的 `cityMapping` 最近城市线性扫描以量化主线程成本。

> 说明：合成数据没有缩略图、真实中文标题与 GPS 坐标，绝对值只用于比较增长趋势；凡未实测的推断均标「静态推断」。

---

## 2. 发现

统计：Blockers 0 / **High 4** / Medium 9 / Low 6（共 19 条）。

### High

#### H1 · 迁移不可重放，且迁移前没有自动备份 → 半应用状态会让后端永久起不来

- **证据**：`apps/backend/app/shared/db/migrations.py:17-33` —— `conn.executescript(path.read_text())` 后**才** `INSERT INTO schema_version` 并 `conn.commit()`；`sqlite3.executescript` 会先隐式提交并逐条自动提交，**整个脚本没有事务包裹**。`db.py:76-94` `ensure_db()` 在已有库上直接 `_apply_pending_migrations()`，异常不捕获、不备份。
- **量化（实测）**：
  - 空库全量迁移 **4,653ms**（76 文件 / 287 条语句 / 54 次 `ALTER TABLE` / 91 个 `CREATE INDEX`），已是最新时再跑 **1ms**（幂等路径正常）。
  - 模拟"脚本执行完、版本号未写入"（`DELETE` 掉最后一条 `schema_version` 后重跑）→ **`sqlite3.OperationalError: duplicate column name: private`**，`migrate()` 直接抛出。真实升级场景中 `.sql` 里的 `ALTER TABLE ... ADD COLUMN`、`CREATE INDEX`、5 个重建表脚本（`0008_series.sql`、`0009_library_types.sql`、`0014_workbench.sql`、`0018_category_tree.sql`、`0053_resource_movie_type.sql`，均为 `CREATE 新表 → INSERT SELECT → DROP 旧表 → RENAME`）都会在此状态下失败。
- **影响**：任何一次升级（每次启动都会补跑迁移）在迁移窗口内断电/强杀/崩溃，库就停在"部分新结构 + 版本未记"的状态；下次启动 `ensure_db()` 抛错 → 后端永不就绪，Electron 只弹 `BACKEND_FAILED`。`database_file_ready()`（`db.py:70-73`）只看文件非空，救不了这个状态；仓库内**没有**迁移前自动备份（`service.py:421-446 backup_database()` 只能从设置页手动触发）。重建表脚本里 `DROP TABLE`/`RENAME` 之间崩溃还可能造成表暂时缺失。
- **建议**：①迁移前自动冷备（`sqlite3.Connection.backup()` 到 `backups/pre-migrate-<version>-<ts>.db`，失败即中止升级）；②把"执行脚本 + 写版本号"放进同一显式 `BEGIN IMMEDIATE ... COMMIT`（或对每个脚本包 `SAVEPOINT`）；③让脚本可重放（`ADD COLUMN` 前查 `pragma_table_info`、`CREATE TABLE IF NOT EXISTS`），至少让 `duplicate column`/`already exists` 可跳过；④启动失败时用最近备份自动回滚并告知用户。
- **置信度**：高（机制读码 + 崩溃重放已复现）。

#### H2 · 导入写事务跨越"文件复制 + ffprobe"，并发写 5.5 秒后硬失败

- **证据**：`apps/backend/app/library/application/import_service.py:300-337` —— `add_resource(..., commit=False)` 已发出 INSERT（SQLite 隐式 `BEGIN` 从此刻持 RESERVED 写锁），随后 `:312 asyncio.to_thread(layout.place_primary, ...)` 复制文件、`:317 asyncio.to_thread(self._probe, ...)` 跑 ffprobe，最后 `:337 await resources.commit()`。系列导入同构（`:505`、`:556`；`:746`）。
- **量化（实测，WAL + `busy_timeout=5000`）**：写者 A 未提交时，写者 B 的 INSERT 在 **5,516ms** 后抛 `sqlite3.OperationalError: database is locked`；同窗口内 B 的 SELECT 仅 **0.2ms**（WAL 读不被写阻塞）。一个 1GB 视频的复制 + ffprobe 在本机 SSD 约 1–3s，机械盘/网络盘可达数十秒（静态推断）。
- **影响**：导入大视频期间，一切并发写（`tasks` 进度镜像、设置保存、用户编辑、刮削落库、`_persist_ai_job`）会在 5.5s 后失败。`app/library/api/imports.py:167-185 _mirror_progress` 每 1s 写一次进度且 `except Exception: pass` **吞掉错误**，表现为"进度条静默停滞"而不是报错——这解释了用户视角的"导入卡住但没报错"。
- **建议**：把"探测/复制"移到事务**之前**（先 `probe` 源文件、算出 sha256/尺寸，再 `BEGIN` → INSERT → 提交），或缩短事务为"纯 DB 写入"（复制完成后再单条 INSERT/UPDATE）；`_mirror_progress` 至少记录 `database is locked` 次数用于诊断。
- **置信度**：高（事务边界读码 + 锁超时实测）。

#### H3 · `_auto_index_loop` 每 30 秒全量扫描 + 逐图片 stat/sha256（默认开启）

- **证据**：`app/main.py:106-121`；默认值 `app/shared/config.py:34-36`（`auto_index=True`、`auto_ocr=True`、`auto_index_interval=30`）；`app/ai/application/image_actions.py:41-49`；`app/ai/application/image_source.py:31-51`（`SELECT r.id, f.path FROM resources r JOIN files f ... WHERE r.type='image' AND r.status='active'`，**无 LIMIT**）、`:54-84`、`:17-23`（`source_revision` = `path.stat()` + `hashlib.sha256(json.dumps(identity))`）。
- **量化**：每轮（30s）固定发生
  - 2 次全量 `resources ⋈ files` 取回（`pending_ocr` 取 primary；`has_pending_vectors` 取 primary+thumbnail），行数≈1N 与 ≈2N；
  - 线程池内 `path.is_file()` ≈ N + 2N 次 stat；
  - `analysis_key()` 再对每行做 1 次 stat + 1 次 sha256；
  - `image_ai_results` 全量读入 Python dict（capability 过滤）。
  以 1 万张图片计：每轮约 **3 万次 stat**，每天 2,880 轮 ≈ **8,600 万次 stat + 8,600 万次 sha256**（静态外推；真实库当前仅 208 资源/519 文件，成本尚未显现）。这些工作跑在 `asyncio.to_thread` 里，但每轮仍要占满线程池一段时间，并与导入/缩略图争夺 GIL 与磁盘。
- **影响**：库越大空转成本越高；笔记本上表现为"挂着不动也一直有磁盘/CPU 活动"，且 `ORDER BY r.id DESC` 让每轮都停在最新（未索引）一侧。
- **建议**：把"待处理集合"变成增量式——新增 `image_ai_queue`/`resources.ai_scanned_at` 或复用 `updated_at > last_scan` 游标，只在导入/编辑后入队；`pending_ocr/pending_inputs` 的路径存在性检查由"每次全量 stat"改为"记录时校验 + 失败重试队列"；对 1 万+ 图片给出 `auto_index_interval` 的下限或退避策略。
- **置信度**：高（读码确证；成本为按当前真实库线性外推）。

#### H4 · 21 个外键子列缺"最左列索引"，级联删除慢约 50×

- **证据（复核后重算，2026-12-12 二轮）**：对全量迁移后的空库做 `PRAGMA foreign_key_list × index_list` 枚举，口径为"索引列前缀 == 外键子列（按 FK 顺序）"，partial 索引不算覆盖。**基线（0078 之前）真缺口 21 条**（若连 rowid 别名也算则是 29 条）：`ai_index_version_attributes/hashes/vectors.resource_id`（PK 首列是 `version_id`，顺序不匹配）、`resource_tags.tag_id`、`novel_rule_hits.rule_id`、`episodes.file_id`/`cover_file_id`、`extras.file_id`/`cover_file_id`、`episode_files.file_id`、`franchises.cover_file_id`、`seasons.cover_file_id`、`categories.parent_id`、`consumption_events.resource_id`、`download_tasks.target_resource_id`、`prompt_saves.resource_id`、`prompt_history.save_id`、`ai_search_feedback.resource_id`、`persons/characters.cover_resource_id`、`timeline_notes.saved_view_id`（只有 `WHERE scope='saved_view'` 的 partial 索引，FK 校验用不上）。
- **已修**：`0078_fk_leftmost_indexes.sql` 补 16 条；二轮发现复合主键顺序不匹配的 5 条仍缺，`0080_fk_leftmost_indexes_2.sql` 补齐（含本报告量化的 `ai_index_version_attributes.resource_id`）。复测：全库枚举缺口 **0**，`EXPLAIN QUERY PLAN` 全部 `USING COVERING INDEX`，真实库副本上 0080 耗时 8.8ms、二次 `migrate()` applied=0。
- **不建的 8 条**：`ai_documents/ai_hashes/ai_vectors/comic_progress/novel_progress/person_profiles/playback_progress/ai_subtitle_sources` 的外键子列就是单列 `INTEGER PRIMARY KEY`（rowid 别名），等值查找走 `SEARCH ... USING INTEGER PRIMARY KEY`；实测 2000 父/2000 子级联删除：rowid 子表 **2.6ms** ≈ 有索引 5.5ms，无索引 127.9ms，再建普通索引只会多一棵重复 B 树、放大写入。
- **量化（实测，5 万资源副本 + 100 万行 `ai_index_version_attributes`）**：删除**单个**资源 `174.1ms / 281.6ms / 303.0ms`；加上 `resource_id` 索引后 `6.1ms / 3.2ms / 3.0ms` → **约 50×**。真实库该表当前 4,408 行（208 资源 ⇒ 21 属性/资源），5 万资源即约 **105 万行**；`ai_vectors` 189 行已达 387KB（≈2KB/向量），5 万资源 ≈ 100MB，`ai_index_version_vectors` 同量级。
- **影响**：`foreign_keys=ON` 下，删除/清空回收站（一次 1,000 条）从"约 3–6s"变成"约 3–5 分钟"（1000 × ~200ms，线性外推），且每条删除是独立写事务，期间还会持续与 H2 的写冲突叠加。
- **建议**：对 `resource_id`/`file_id`/`save_id` 这类高基数外键补 `CREATE INDEX`（已在 0078/0080 一次性补齐）；长表（`ai_index_version_*`、`consumption_events`）的 FK 上索引是硬需求；批量删除改为单事务 + `DELETE ... WHERE id IN (...)`；后续新增带 FK 的表必须在同一迁移里给子列建索引，`tests/test_fk_indexes.py` 已改为"全库枚举缺口必须为空"的计算式断言，可拦住回归。
- **置信度**：高（实测 + DDL 全量枚举）。

### Medium

#### M1 · 搜索是"全表扫 + 逐行子查询"，FTS5 并没有收窄扫描

- **证据**：`app/library/infrastructure/resource_query.py:42-46`（每次 SELECT 都挂 `NOT EXISTS(WITH RECURSIVE ...)` 隐私判定）、`:48-49` `FTS_MIN_Q = 3`、`:145-166`（`q` 命中时 `text_hit` 走 FTS，但 `cat_hit`/`tag_hit`/`file_hit` 仍是 `lower(...) LIKE '%q%'` 的相关 EXISTS，整体以 `or_(...)` 组合）。
- **量化（实测 5 万合成资源，`q=keyword`）**：完整搜索 **101ms**；`EXPLAIN QUERY PLAN` 显示 `SEARCH resources USING INDEX idx_resources_status (status=?)` → `LIST SUBQUERY 1 / SCAN resource_fts VIRTUAL TABLE` → 3 个 `CORRELATED SCALAR SUBQUERY` → `USE TEMP B-TREE FOR ORDER BY`。即**仍是全表扫描**，FTS 只作为逐行子查询参与 OR；纯 FTS+排序为 **60ms**。另测：`files.path LIKE` 回退 23.6ms、60 字符级 `q` 下 `title LIKE '%xx%'` 0.4ms（命中早停）。
- **影响**：搜索成本 O(N) 且带 3 个相关子查询，与容量文档 §8"FTS 从 449ms 降到 205ms"的改善一致，但**结构性瓶颈未变**：50k→200k 预计 400ms+（静态推断）。中文两字查询（`FTS_MIN_Q=3` 以下）整段落到 4 列 `lower(...) LIKE`。
- **建议**：把"文本命中"改为集合交集而非 OR——`resources.id IN (SELECT rowid FROM resource_fts WHERE resource_fts MATCH ?)` 单独走一条 SQL，再对 `cat/tag/file` 三路各自 `IN (SELECT ...)` 取并集（SQLite 可用 `UNION` 物化后 join），避免 planner 退化成 status 索引全扫 + 逐行子查询；短词查询至少加 `resources.title LIKE 'x%'` 前缀索引路径。
- **置信度**：高（实测 + 查询计划）。

#### M2 · 默认列表：`include_total=True` 双查询、深 offset 线性退化、`list_mixed` 只支持 offset

- **证据**：`app/library/application/use_cases.py:133-270`（`include_total: bool = True`；`fetch = limit + 1`；`use_keyset` 需 `after_key` 与 `after_id` 同时存在；`mixed_ok` 分支走 `self._resources.list_mixed(limit, offset, ...)`）；`app/library/infrastructure/repositories_resources.py:1166-1210`（`list_mixed` = `UNION ALL` 子查询 + `COUNT(*) FROM (union)`，**offset 分页、不返回游标**）。
- **量化（实测，合成库；10k → 50k）**：首屏 `6.6ms`（10k 0.4ms）；`OFFSET 25000` **279ms**（10k 时 7.5ms，keyset 同场景 6.7ms）；`count(*)` **32.7ms**（10k 2.8ms）；按文件体积排序 `97.1ms`（10k 18.9ms，`ORDER BY (SELECT SUM(f.size) FROM files ...)` 对每行 3 次相关子查询）；隐私 CTE 让同一查询从 0.4ms 升到 1.7ms（10k）。DB 体积 50k ≈ 38MB。
- **影响**：每次改筛选/排序 = list + count 两次往返（前端 `useResourcePage.ts:136` 首屏 `includeTotal: !append`，`refreshTop` 固定 `true`）；前端触底用 keyset，所以深 offset 主要由 `list_mixed`（全库混排视图第 2 页起）与外部脚本承担。
- **建议**：①`list_mixed` 同样支持游标（`ts,rid` 已是天然排序键，可直接 keyset）；②"按体积排序"改为 `files` 上预聚合列或 `resources.size_bytes` 冗余列 + 索引；③首屏 `total` 可延后到用户停留 >300ms 再取（或仅在筛选面板打开时取）。
- **置信度**：高（实测 + 读码）。

#### M3 · 全库混排视图的"加载更多"实际是重复请求首页（分页契约不对称）

- **证据**：`use_cases.py:190-200`（`mixed_ok` 要求 `after_key is None`，命中后 `return ResourcePage(items, total, limit, offset, has_more)`，**不带 `next_key`/`next_id`**）；`useResourcePage.ts:117-140`（前端只传 `limit/sort/.../afterKey/afterId`），**从不传 `offset`**；`use_cases.py:238-245`（`use_keyset` 需 `cursor_key is not None`，此处为 `None` ⇒ 回落到 `offset`，而前端未给 ⇒ `offset=0`）。
- **影响**：在"全库"（无类型/无筛选、默认排序）视图里点"加载更多"，每次都返回第 1 页 → 前端按 id 去重后列表不增长、`hasMore` 仍为 true、按钮一直可点，形成"无进展的重复请求循环"（每次一次 list 查询）。这是可复现的用户可见缺陷，且浪费后端查询。
- **建议**：`list_mixed` 返回与普通路径同形的游标（`next_key = ts`、`next_id = rid`），或前端在混排视图明确改用 offset 并把 `offset = items.length` 传下去；两者选其一，别让契约一半游标一半 offset。
- **置信度**：高（读码确证；未启动应用实录）。

#### M4 · 首屏窗口要等后端就绪才创建，冷启动 2s+ 无窗口（最坏 15s 才看到失败）

- **证据**：`apps/desktop/src/main/index.ts:403-418`（`const backend = await startServices()` → `backendUrl = …` → `createWindow()`；`catch` 里才 `createWindow()`）；`apps/desktop/src/main/infrastructure/services/config.ts:48-49`（`BACKEND_HEALTH_TIMEOUT` 默认 15000、`BACKEND_HEALTH_INTERVAL` 默认 300）。
- **量化（实测）**：`import app.main`（FastAPI + SQLAlchemy + PIL + 全部 router 装配）**1,588ms**（热文件系统、CPU 空闲）；叠加 uvicorn 绑定、`ensure_db()`、`tasks` 恢复、健康检查 300ms 粒度 → 冷启动到窗口出现 ≈ **2s 起**；首次安装/升级再叠加 **4,653ms** 迁移（H1 实测）；后端起不来时用户要盯着空桌面最多 **15s** 才等到错误提示。
- **影响**：首屏白屏时间 ≈ 后端全链路启动时间；无 splash、无骨架屏，"点开没反应"的观感直接由 H1/H3 之外这条时序决定。
- **建议**：先 `createWindow()`（渲染 loading/splash）再 `await startServices()`，用 IPC/事件在就绪后切 UI；健康检查首轮间隔降到 100ms 后指数退避；把"迁移中"作为可展示状态。
- **置信度**：高（读码 + 导入耗时实测；端到端秒表未做，因不启动常驻服务）。

#### M5 · 入口 chunk 5.86MB（gzip 1.39MB），naive-ui/video.js 进首屏

- **证据**：`apps/desktop/out/renderer/assets/index-DACN8aho.js` = 5.86MB / gzip 1,389KB（既有产物，未重新构建）；路由已全部懒加载（`renderer/src/router/route.ts` 37 处 `() => import(...)`，入口只有 `main.ts` 的 16 个 import）；但入口 chunk 内可见 naive-ui 组件与 video.js 代码（`naive` 出现 464 次、`video.js` 30 次、`N{Dropdown,Form,FormItem,Icon,Menu,…}` 标识符 27 个）；`main.ts:5` 还 `import mdi from '@iconify-json/mdi/icons.json'`（该 JSON 源文件 3.0MB，产物中未见完整 mdi 字符串，应被裁剪/另分块）。
- **量化（实测）**：`new vm.SourceTextModule(entry)` parse+compile **41ms**（Node 22；仅解析，不含执行与 DOM）；对照 `ModelCanvas` 1.64MB→14ms、`city-timezones` 1.60MB→6ms。浏览器/Electron 还要加 V8 执行 naive-ui 初始化与 6 个 CSS 注入，未实测（静态推断：数十到数百 ms 量级）。
- **影响**：首屏下载+解析+执行固定成本；`video.js` 对"只看图片库"的用户是纯浪费。
- **建议**：`video.js`/`vue-video-player` 移到播放器组件内动态 import；naive-ui 按需引入（`unplugin-vue-components` 或按组件 import），把 `NDataTable/NForm` 等重组件挪出入口；给入口设 `manualChunks`（vue/pinia/naive-ui 分开）以便缓存命中。
- **置信度**：中（体积与 parse 实测；执行成本为推断）。

#### M6 · `watch-revision` 3 秒常驻轮询（含窗口最小化）

- **证据**：`renderer/src/hooks/useWatchAutoRefresh.ts:11`（`POLL_INTERVAL_MS = 3000`）、`:31-35`（`setInterval`，挂在 App 壳，全局生效，无 `document.hidden` 判断、无退避）；`infrastructure/http/resources.ts:18-25` `getWatchRevision()` 每次一次 HTTP + 后端一次 DB 读。
- **量化**：**1,200 请求/小时**、28,800/天，无论用户是否在操作；每个请求经 `require_token`/`log_requests` 中间件并开一个 AsyncSession。
- **影响**：笔电常驻耗电与 HTTP/日志噪音；后端在 H2 类写冲突或 H1 类慢迁移时还会被这些请求放大。
- **建议**：改为事件驱动（后端 SSE/WebSocket 或长轮询）或把间隔退避到 15–30s，并在 `document.hidden`/窗口最小化时暂停/降到 60s。
- **置信度**：高（读码确证）。

#### M7 · 地图"城市视图"是 O(点数 × 7,329) 的逐点最近城市线性扫描

- **证据**：`renderer/src/components/PhotoMap/index.vue:224-239`（每个点调 `nearestCity(lat, lng)`，内部 `for (const city of CITIES) haversine(...)` 全量比较）、`:240-260`（再按城市名 `Map` 分组做网格）、`:291-302`（`city-timezones` 的 `cityMapping` 运行时加载 7,329 城市）。
- **量化（实测）**：Node 22 下同一算法：**1,000 点 76ms、5,000 点 351ms**；10,000 点外推 ≈ **700ms**，且发生在 `onMounted`（`:469-474`）后的主线程上，期间地图交互卡顿。合成库 5 万资源按 5% 带 GPS 估算 ≈ 2,500 点 → ~190ms（静态外推）。
- **影响**：一次性成本、不随滚动累积，但点数上万时首次进入地图视图明显迟滞；虽不阻塞首屏，却是"虚拟化已做"的例外（文档 §7 的"地图视口加载 B8"只优化了**取点**，没优化**分组**）。
- **建议**：给城市建网格索引（lat/lng 取整后 `Map<cell, City[]>`，先查 9 宫格再精确比较）或按需分页分组；分组结果按视口/缩放级别缓存，避免每次进入重算。
- **置信度**：高（算法同构实测）。

#### M8 · 备份/恢复与迁移无联动：备份目录无保留策略，恢复不校验 schema 版本

- **证据**：`app/settings/application/service.py:417-446`（`backup_dir()` = `<数据目录>/backups`；`backup_database()` 用 `sqlite3.backup()` 生成 `library-<ts>.db`，**无删除/轮转**）；`app/settings/application/restore.py`（两阶段恢复，`grep migrate` 无命中 → 恢复后不校验/不触发版本对齐，靠下次启动 `ensure_db()` 自行补跑）。
- **影响**：`backups/` 只增不减（每次备份 ≈ 当前库大小，500MB 库备份 10 次即 5GB）；恢复一个旧版本备份后直接进入 H1 的"逐脚本补跑"路径，中间任何失败同样不可自动回滚。
- **建议**：备份保留 N 份（默认 3–5）+ 恢复前记录来源版本；恢复完成后显式跑一次"只读版本比较"并在 UI 告知将升级到哪个版本。
- **置信度**：高（读码确证）。

#### M9 · `tasks.prune()` 是死代码 → `tasks` 表只增不减

- **证据**：`app/shared/tasks.py:219-233` 定义 `prune(session, days=RETENTION_DAYS)`（`RETENTION_DAYS = 7`，`DELETE FROM tasks WHERE state IN (...)`）；全仓 `grep prune` 仅命中该定义与 `main.py:92 _prune_ai_failures`（那是删 `ai-failures/` 目录），**无任何调用点**。
- **量化**：真实库 `tasks` 43 行（36 done）；导入/刮削/AI 每完成一个任务就多一行 + 进度镜像每秒 UPDATE。
- **影响**：长期使用后首页任务列表查询与 `tasks` 表扫描线性变慢；清理逻辑存在但从未生效（口径上也算文档/实现不一致）。
- **建议**：在 `_auto_index_loop` 或启动 `lifespan` 里每天调一次 `prune()`；或迁移到"保留最近 N 条 + 按天归档"。
- **置信度**：高（grep 确证）。

### Low

#### L1 · `JustifiedMediaGrid` 每次 tiles 变化全量重排，滚动未做 rAF 节流

- **证据**：`components/JustifiedMediaGrid/index.vue:81-95`（`layout = computed(() => justifiedLayout(props.tiles.map(...), {...}))` 对**全部** tiles 重算；`:148-151` `@scroll="onScroll"` 直接 `syncGridWindow()`，无 `requestAnimationFrame`/时间片）。
- **量化**：窗口化本身是 O(log n) 二分（`domain/gridWindow.ts:56-74`，overscan 600px）+ 引用比较避免重渲染，这点做得好；但 loadMore 追加一页时 `justifiedLayout` 对 n+80 个 ratio 全量重排（n≈1k 时约 1–3ms/次，静态推断），滚动时每事件至少读 2 次布局属性。
- **建议**：滚动回调包一层 `rAF` 合并；追加页面只排"新增段"（或按 200 项分块 memo）。
- **置信度**：中（读码 + 复杂度分析，未在浏览器 profile）。

#### L2 · 刮削 worker 在分区上下文里 `sleep(0.25)`，并整段占用"后台写者"计数

- **证据**：`app/scrape/application/queue.py:59-79`（`async with background_write(): ... await asyncio.sleep(0.25)`）；`app/shared/maintenance.py:41-48`（`background_write()` 只是迁移准入计数，`while not try_begin_write(): await asyncio.sleep(0.2)`），`reserve_relocation()` 要求 `_background_writers == 0`。
- **影响**：`background_write` 不是 DB 写锁（这点没问题），但它从"开始刮削（含网络搜索 N 秒）"一直计数到 `sleep(0.25)` 结束；期间"迁移数据目录"（`settings/application/relocate.py`）会一直等不到准入 → 用户点"迁移数据目录"可能长时间无响应（与 backend-auditor 的"刮削导致迁移饥饿"结论同源）。
- **建议**：只在真正落库的短区间内计数；`sleep(0.25)` 移到上下文外；迁移侧给"等待写者"一个可见进度与超时提示。
- **置信度**：中（读码确证机制；未实测迁移阻塞时长）。

#### L3 · "库文件就绪"判定太弱：非空即视为可信

- **证据**：`app/shared/db/db.py:70-86`（`database_file_ready()` = `path.is_file() and st_size > 0`；为真则只补跑迁移，不做 `PRAGMA integrity_check`/版本上限检查）。
- **影响**：半损坏或被外部工具截断的库会被当作正常库继续迁移（叠加 H1 直接不可恢复）；备份恢复失败留下的中间文件同理会"看起来就绪"。
- **建议**：启动时对库做一次轻量 `PRAGMA quick_check`（大库可跳过）或 `PRAGMA user_version` 上限校验；识别到"版本号 > 代码支持的最大版本"时明确报错而不是继续跑。
- **置信度**：中（读码确证；影响面取决于外部损坏概率）。

#### L4 · 向量体积线性无归档：实测 ≈2KB/条，5 万资源 ≈100MB 且无 float16/量化

- **证据**：真实库副本 `ai_vectors` 189 行 = 387,072 B（≈2,048 B/行，与 512 维 float32 一致）；`ai_index_version_vectors` 368 行、`ai_index_version_attributes` 4,408 行（21 属性/资源）、`ai_index_version_hashes` 368 行；无 TTL/归档任务（`grep` 无 prune 命中这些表）。
- **影响**：与 `docs/product/容量与性能.md` §4 的估算（5 万 ≈100MB）一致；但版本表随每次全量重建**再复制一份**（vectors+attributes+hashes），多次重建后磁盘占用是 N 倍。旧 version 行只有 `index_versions.py:111` 的显式删除路径（需调用方触发）。
- **建议**：旧 `version_id` 数据按"保留最近 2 版"清理；vectors 落库前考虑 float16（文档已提，代码未做）。
- **置信度**：高（体积实测 + 读码）。

#### L5 · 短查询（<3 字，中文常见）整段走 4 列 LIKE

- **证据**：`resource_query.py:48-49`（`FTS_MIN_Q = 3`）、`:153-166`（不足 3 字时 `or_(title/author/description/synopsis LIKE '%q%')`）。
- **量化**：50k 库 `q` 2 字时实测 0.4–24ms（取决于早停）；但这是**必然全表扫**，随库线性增长；中文最常见的就是两字词（"风景""人物"）。
- **建议**：为 2 字查询加 `resources.title LIKE 'q%'`（前缀可用索引）作为快路径，或上 unigram tokenizer 的第二索引；至少在文档里标注该退化路径的实际成本。
- **置信度**：高（读码 + 实测）。

#### L6 · `docs/product/容量与性能.md` 内部矛盾（§2/§3 未随 §7/§8 更新）

- **证据**：文档头部仍写"状态：分析记录 / **待验证**（2026-10-22）"；§2 表格与 §3 仍称"图片网格未真正虚拟化""时间线接口一次返回全部照片，前端全部渲染""搜索仍是 LIKE，不做 FTS5"；而 §7 已勾选 `[x] 时间线分页/窗口化(B6 keyset)`、`[x] 图片网格虚拟滚动(B7 gridWindow.ts)`、`[x] 地图视口加载(B8)`、`[x] FTS5+中文分词(0050 trigram)`。
- **核对结果**：§7 的 4 项"已做"**与代码一致**（`domain/gridWindow.ts`、`use_cases.py` keyset、`PhotoMap` 视口参数、`0050_resource_search_fts.sql` + `FTS_MIN_Q`）；§7 未勾选项也**确实未做**（地图城市面板仍是逐点最近城市线性扫描，见 M7，实测 5,000 点 351ms；缩略图/EXIF 后台任务与失败重试；AI 内存/磁盘上限）。§8 的瓶径判断（10k 舒适、50k 后端可接受、真瓶颈是真实缩略图/解码与全量契约）与我实测方向一致。
- **影响**：读者按 §2/§3 会得出"UI 还没虚拟化"的错误结论，与 §7/§8 自相矛盾；"待验证"标签也已过期。
- **建议**：把 §2/§3 改写为"2026-10-22 历史快照"并指向 §8；头部状态改为"已复测（2026-12-05）"；把本文的写入侧风险（H1/H2/H4）补进 §5 扩容顺序。
- **置信度**：高（逐条对照）。

---

## 3. 容量与性能结论

### 3.1 我的独立实测（合成库，10k/50k，单机热缓存）

| 场景 | 10,000 | 50,000 | 备注 |
|---|---:|---:|---|
| 列表首屏（80 条，默认排序） | 0.4ms | 6.6ms | 隐私 CTE 使 10k 从 0.4→1.7ms |
| 列表深页 `OFFSET 25000` | 7.5ms | **279ms** | 前端已用 keyset（同条件 6.7ms） |
| `count(*)`（同过滤） | 2.8ms | **32.7ms** | 首屏与 `refreshTop` 都会触发 |
| 按文件体积排序 | 18.9ms | 97.1ms | 3 次相关子查询/行 |
| FTS 单关键词 | — | 22.7ms（+count 45.3ms） | trigram |
| **完整搜索（OR + 3 子查询）** | — | **101ms** | 计划为 status 索引全扫 + TEMP B-TREE |
| LIKE 回退（路径） | — | 23.6ms | 全表扫 |
| DB 体积 | 5.7MB | 38.1MB | 与文档 7.2/33.9MB 同量级 |

### 3.2 与 `容量与性能.md` 的对齐

- **结论方向一致**：10k 舒适、50k 后端"可接受"（我的首屏 6.6ms/深页 279ms/搜索 101ms 与文档 76/134/205ms 同量级，差异来自合成数据的标题长度、隐私 CTE 与索引分布）。
- **§7 勾选状态可信**：4 项"已做"均能在代码中定位到实现（见 L6）。
- **文档缺的**：容量文档只讨论"读侧 + UI 渲染"，**完全没有覆盖写侧**——H1（迁移不可重放、无迁移前备份）、H2（长写事务 + 5.5s 锁超时）、H3（30s 全量 stat 扫描）、H4（21 个外键子列缺索引导致级联删除 50×）这四条才是"库越大越难用"的主因，且都在 §2 表格之外。
- **舒适容量修正**：读侧仍可维持"2k–5k 舒适 / 1 万可用 / 5 万需专项"；但**写侧（导入、删除、升级）在大库上会更早出问题**——迁移在 50k 库上每个重建表脚本要搬 5 万行（静态推断，空库已 4.6s/76 脚本），删除 1000 个资源在 H4 不修的前提下约 3–5 分钟。

### 3.3 值得肯定的部分（避免只列问题）

- PRAGMA 齐全：WAL + `foreign_keys=ON` + `busy_timeout=5000` + `synchronous=NORMAL` + 8MB cache（`db.py:25-33`）；读多写少的取舍是对的。
- 列表接口：`limit+1` 判 `has_more`、keyset 游标、`include_total=false` 跳过 count、排序白名单（`use_cases.py`）；前端 `requestId` + `AbortController` + append 去重（`useResourcePage.ts:85-172`），没有逐键请求风暴（两处搜索均 300ms 防抖）。
- 网格窗口化是真二分 + overscan 常量 + 引用比较（`gridWindow.ts`、`JustifiedMediaGrid/index.vue:97-118`）。
- 缩略图走 HTTP + `?v=<updatedAt>` 缓存击穿（`mediaUrl.ts:12-17`），`loading="lazy" decoding="async"` 到位。
- 抽查的聚合路径无 N+1：角色/扮演者用 `IN (...)` 批量 + `group_by` 计数（`repositories_people.py:323-371`）；候选入库走 ORM executemany（`scrape/infrastructure/repo.py:131-146`）。
- 日志与 `ai-failures/` 有保留期（`shared/log.py`、`main.py:92`、`config.py:38/65`）。

---

## 4. 未覆盖 / 存疑

1. **未在真实 10 万资源库上压测**：全部 10k/50k 数据为合成（无缩略图、无真实中文标题、无 GPS），绝对毫秒数不应当作真实媒体库体验。
2. **图片处理内存峰值未测**：`Pillow`/HEIC 解码、缩略图生成的峰值内存与并发度只做了读码（导入是逐文件顺序 `to_thread`，未见并发放大），未采样 RSS；`ffprobe` 并发度也未实测。
3. **前端真实渲染成本未测**：未启动 Electron，滚动帧率/长列表内存/`justifiedLayout` 实际耗时均为复杂度推断；入口 chunk 的**执行**成本（naive-ui 初始化）未测，只测了 parse+compile 41ms。
4. **Windows `stat` 单价未标定**：H3 的"3 万 stat/轮"是按 NTFS 本地盘量级外推；网络盘/机械盘上会显著更差，但未实测单次耗时。
5. **ORM 层 N+1 只抽查**：`repositories_people`、`replace_candidates`、`attach_*`（`id IN` 分批）未见问题；未逐条核对全部 `selectinload`/`lazy=` 用法（后端 correctness 报告已覆盖关系加载，二者可互相印证）。
6. **迁移在"有数据的大库"上的增量耗时未测**：5 个重建表脚本在 5 万行上的复制成本为静态推断（未构造"旧结构 + 5 万行 → 升级"的实验库）。
7. **`ai_index_version_*` 的清理调用点未全查**：只确认 `index_versions.py:111` 有显式删除路径，是否被重建流程自动调用未逐条追。
8. **WAL 增长与 checkpoint**：未设 `journal_size_limit`/`wal_autocheckpoint`，实测 `-wal` 688KB（真实库）；长事务（H2）下的 WAL 膨胀未压测。

---

## 5. 总体结论

1. 读侧（列表/搜索/时间线/地图视口）在 50k 资源下仍可用，文档 §7/§8 的"已优化"声明与代码一致；主要读侧残留是**搜索仍是全表扫 + 逐行子查询**（101ms/50k）与深 offset（279ms）。
2. 写侧才是短板：迁移不可重放且无迁移前自动备份（崩溃即永久起不来）、导入写事务跨文件复制与 ffprobe（并发写 5.5s 后硬失败且进度静默）、21 个外键子列缺索引（0078/0080 已补齐，级联删除慢 ~50×）。
3. 常驻开销被低估：`auto_index_loop` 默认 30s 一轮全量 join + 3N 次 stat/sha256，`watch-revision` 3s 轮询 1,200 次/小时。
4. 首屏时序由后端启动决定（`import app.main` 1.59s，迁移 +4.6s，窗口在后端就绪后才创建，最坏 15s 才提示失败）；入口 chunk 5.86MB 属可优化项而非主因。
5. 建议优先修 H1（备份 + 事务化迁移）、H2（把复制/探测移出事务）、H4（补 FK 索引），再处理 H3 与 M1/M4。
