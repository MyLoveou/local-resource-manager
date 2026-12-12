# 后端正确性与健壮性审查

- 审查对象：`D:\Project\资源管理器`（后端 `apps/backend`，Python 3.14，venv `apps/backend/.venv`）
- 审查日期：2026-12-12
- 审查者：backend-auditor（只读审查，未修改任何源码/测试/配置，未 commit/stash）
- 结论摘要：无 Blocker；3 项 High（导入并发、刮削无超时导致迁移饥饿、dict 错误体前端不可读）；7 项 Medium；6 项 Low。未提交的 infra 漫画 provider 实现质量可用，主要风险不在它自身，而在它把"每次漫画导入自动刮削"扩到了 3 个含 18+ 站点的渠道。

---

## 1. 范围与方法

**范围**：`app/library/{api,application,domain,infrastructure}`、`app/scrape`、`app/tasks_api`、`app/ai`、`app/settings`、`app/shared`。

**方法**：
1. 从 API 入口（`app/*/api/*.py`、`app/api/router.py`）倒查依赖注入 → 应用服务 → 仓储 → session，重点看 commit/rollback 边界与异常出口。
2. 按任务给定入口做定向检索：`except Exception`、`await session.commit()`、`session.begin()`、`asyncio.create_task`、`BackgroundTasks`、`background_write`、`remove_tree`。
3. 并发/任务部分逐文件通读 `scrape/application/{queue,jobs,enqueue,task_recovery}.py`、`library/application/import_service.py`、`settings/application/restore.py`、`library/api/game_sessions.py`。
4. 契约部分对照 `app/shared/api_envelope.py` + `app/shared/errors.py` + 桌面端 `infrastructure/http/client.ts`，确认错误体能否被前端正确消费。
5. 未提交改动专项：`git status` / `git diff` 的 backend 部分 + 上游依赖 `D:\Project\infra\infra-platforms` 源码交叉核实（签名、aclose、key 结构、超时）。
6. 定向测试：`apps/backend/.venv/Scripts/python.exe -m pytest tests/test_infra_comics.py -q` → **6 passed**（0.30s）。未跑全量。

**判定口径**：每条标注「确认」（读码即可确证的事实）或「推测」（依赖时序/外部输入，未能构造复现）。

---

## 2. 发现

统计：Blocker 0 / High 3 / Medium 7 / Low 6（共 16 条，另有 8 条"未覆盖/存疑"见第 4 节）。

### High

#### H1 导入协程池 `gather` 未开 `return_exceptions`，单文件非预期异常会留下"孤儿协程"继续写库
- **证据**：`apps/backend/app/library/application/import_service.py:200`
  ```python
  await asyncio.gather(*(one(path) for path in candidates))
  ```
  `one()` 内部只接住 `OperationalError`（`import_service.py:193`），`_ingest_one` 只接住 `IntegrityError`（`:361`）与 `OSError`（`:366`）；`httpx.HTTPError`（`:332-342` 封面下载）、PIL/ffprobe 抛出的 `RuntimeError`、`enqueue_search_after_import` 内部非 OSError 异常都会逃出 `one()`。
- **触发场景**：一个 20 文件漫画批量导入，第 3 个文件封面 URL 404（httpx.HTTPStatusError）→ `gather` 在第一个异常处立即上抛 → `_execute` 的 `except Exception`（`app/library/api/imports.py:149`）捕获并 `job_store.finish(FAILED)`（`:153`），**单运行锁即时释放**；而其余 17 个 `one()` 协程并未被取消，继续各自 `commit()` 写库。
- **影响**：① 用户看到"导入失败"后立刻重试，新导入与 17 个孤儿协程并发写同一个 SQLite，触发 `database is locked`，进一步制造 `skipped_error`；② 任务终态（failed）与实际副作用（部分资源已入库、封面已落盘）不一致，前端资源数在任务失败后仍增长；③ 日志里只有一条 `logger.exception`，无逐文件归因。
- **建议**：`asyncio.gather(..., return_exceptions=True)`，在 `one()` 外层统一记账（`job.skipped_error += 1` + 记录文件名/异常），并在 `_execute` 的收尾里等待池内协程全部结束再 `job_store.finish`；对 `_ingest_one` 的 except 从 `OSError` 扩到 `(OSError, httpx.HTTPError, RuntimeError)` 并保持每例都 `remove_tree`。
- **置信度**：高（确认：gather 无 `return_exceptions`；异常逃逸路径可静态确证；孤儿协程的"继续写"由 asyncio 语义保证）。

#### H2 刮削作业默认无超时，且 `background_write()` 覆盖整个网络阶段 → 迁移/备份被无限期饿死
- **证据**：
  - `apps/backend/app/scrape/application/queue.py:19`：`JOB_TIMEOUT_SEC = int(os.getenv("SCRAPE_JOB_TIMEOUT", "0"))`，注释写明"0 = 不超时（默认）"。
  - `queue.py:63-79`：`async with background_write():` 包住 `run_search`（含全部 provider HTTP），超时分支（`:70-73`）在默认配置下永不触发。
  - `apps/backend/app/shared/maintenance.py:16-18`：`reserve_relocation()` 要求 `_background_writers == 0` 才能抢到迁移锁；`:40-48` `background_write` 用 0.2s 轮询等待。
- **触发场景**：漫画按 `("mangadex","infracomic","bangumi")` 串行刮削（`jobs.py:174` 逐渠道 await），其中 infra 上游单站超时按 `RuleEngine` 默认 20s（上游 `rules/engine.py:116`）+ 三个站 `gather` 汇总；再叠加 E-Hentai 5s 限速。一次导入触发的后台刮削可占用写门 1-3 分钟；若某个上游挂起（httpx 无 total timeout 时 read 超时可能叠加），窗口无上界。
- **影响**：写门被长事务占用期间，用户点"迁移库/更改库位置"（`reserve_relocation`）反复失败或 409；备份/恢复同样被拒。表现为"刮削时不能整理库"，且没有进度提示。
- **建议**：`SCRAPE_JOB_TIMEOUT` 默认给一个有限值（如 120s）并在设置页暴露；把 `background_write()` 的持有范围收窄到"作业前后两次写库"（`run_search` 内部只在 `replace_candidates`/`save_job` 时进写门），网络阶段不占写门；迁移侧在等锁超时后返回带 `retry_after` 的 409。
- **置信度**：高（确认：代码路径与默认值；"窗口无上界"依赖上游挂起，标注为推测部分）。

#### H3 409 的 `detail` 用 dict 承载业务码，经信封与前端拦截器后用户只看到字面 "error"
- **证据**：
  - 后端抛出：`app/library/api/imports.py:306/313/318/336` → `HTTPException(409, detail={"code": "plan_expired"|"plan_source_changed"|"plan_required", "message": ..., "files": changed})`。
  - 信封：`app/shared/api_envelope.py:132-137` 对非字符串 detail 一律 `message = "error"`，把原 dict 塞进 `data`；`:145-151` 的 `http_exception_handler` 同构。
  - 前端：`apps/desktop/src/renderer/src/infrastructure/http/client.ts:84-86` 只读 `payload.message`，`data` 里的 `code`/`files` 无任何消费者。
- **触发场景**：用户打开导入计划页放几分钟（plan 过期），点"开始导入" → 后端 409 + dict detail → 桌面端弹出/toast 显示 "error"（英文、无语义），且不会引导用户"重新生成计划"。
- **影响**：三处精心设计的可恢复错误语义（需重新生成计划 / 源已变更且列出变更文件 / 缺计划）在 UI 层全部丢失，属于 API 契约实现不完整，而不是文案问题。
- **建议**：二选一并统一：① 信封对 dict detail 做白名单映射（取 `detail["message"]` 作为 `message`，保留 `code`/`files` 到 `data`），前端 `client.ts` 在 `error.code` 上分支；② 改用 `app/shared/errors.py` 的业务异常类型 + 统一 handler，禁止 `HTTPException(detail=dict)`。
- **置信度**：高（确认：三处读码可确证；前端无 dict 分支已 grep 确认）。

### Medium

#### M1 `run_search` 的 except 分支可抛 `InvalidStateError` 逃出队列循环
- **证据**：`app/scrape/application/jobs.py:102-109`
  ```python
  try:                                        # :102
      hits = await _search_channels(...)      # :103
      await repo.replace_candidates(job.id, hits)  # :104
      job.finish(len(hits))                   # :105 内存态变 DONE
      await repo.save_job(job)                # :106
  except Exception as exc:                    # :107
      job.fail(str(exc) or "搜索失败")        # :108 若已 DONE 则抛 InvalidStateError
      await repo.save_job(job)                # :109
  ```
- **触发场景**：`replace_candidates` 成功、`job.finish()` 成功（`:105`），但 `save_job`（`:106`）因 SQLite busy 失败 → 进入 except → `job.fail()`（`:108`）因状态机已 DONE 抛 `InvalidStateError` → 逃出 `_worker_loop` 的 `except Exception`（`queue.py:86-89` 实际会兜住并 `_mark_failed`），但 `_mark_failed` 遇到 DONE 状态直接跳过（`queue.py:35-46`），于是任务行既没 finish 也没 fail。
- **影响**：tasks 表残留 running 状态，只能等下次启动的 `recover_on_startup` 置 interrupted，期间该资源无法再次入队（`create_or_reuse_job` 复用中态 job）。
- **建议**：except 分支先判断 `job.status` 再决定 fail/finish，或把状态机事务化：`finish()` 与 `save_job()` 放进同一个 session 事务。
- **置信度**：中（确认：异常类型与状态机；触发依赖 save_job 失败，属推测组合）。

#### M2 任务终态写入无状态守卫，与取消/恢复路径存在覆盖窗口
- **证据**：`app/shared/tasks.py:121-134`（finish）、`:136-145`（fail）、`:147-154`（cancel）均为无条件 `UPDATE ... WHERE id = :id`（无 `AND state IN (...)`）；对比 `:75-85 requeue_import` 与 `task_recovery.py:76-97 retry_failed_task` 都带状态守卫，说明守卫写法在本仓是既有约定。另 `app/scrape/application/queue.py:47-56` `_close_task` 无守卫地 `tasks.fail`。
- **触发场景**：用户在刮削运行中点"取消"（`tasks_api/router.py:133-149` 只置 `job.cancel_requested=True`，不写 tasks 行）→ 作业自然结束时 `queue.py:74-78` 成功路径写 `tasks.finish`；若期间 `reconcile_tasks` 判定"有别的活动同 key"把该任务 `tasks.cancel`，随后作业完成又 `finish`，把 cancelled 覆盖回 done。
- **影响**：取消语义不生效（UI 显示已完成），且统计口径被污染；任务不可重试。
- **建议**：三处 UPDATE 加 `WHERE state IN ('queued','running')` 并在 `rowcount==0` 时 rollback + 记日志；`cancel_task` 真正写一次 `tasks.cancel`（当前只是打了个取消标记，见 M2 附注）。
- **置信度**：中（确认：无守卫；覆盖窗口为推测）。

#### M3 `OperationalError` 重试耗尽后不清理已落盘文件，配合 sha256 去重形成永久孤儿目录
- **证据**：`apps/backend/app/library/application/import_service.py:193-199` 重试耗尽只 `logger.warning` + `job.skipped_error += 1`；对比 `:361/:366/:373/:378` 的 IntegrityError/OSError 分支都 `remove_tree(package.root)`。sha256 去重在 `:262`（`file_exists_by_sha256`）发生在 `resources.create` 之前。
- **触发场景**：文件已 `layout.place_primary` 拷进 library（`:303-311`）、`commit()` 因 database is locked 失败 → 重试 4 次仍失败 → 计数 skipped_error，目录留在 library。用户重试导入 → 该文件 sha256 未入库（未提交），仍会再拷一次，若目标目录已存在则可能走 `file_exists_by_path` 之外的路径重复占位；若不重试，孤儿文件永久占盘且不出现在资源列表。
- **影响**：磁盘泄漏（用户不可见）、"导入统计数与磁盘占用对不上"，且无清理入口。
- **建议**：重试耗尽分支统一 `remove_tree(package.root)`；把 package 目录注册进一个"待清理"表，启动时回收。
- **置信度**：高（确认：代码路径；孤儿目录的必然性由 place_primary 先于 commit 保证）。

#### M4 恢复包上限依赖 zip 中央目录声明尺寸；回滚不删半拷贝目录
- **证据**：`apps/backend/app/settings/application/restore.py:45` 用 `sum(info.file_size for info in infos) > 8GiB` 判定"解压后过大"——`file_size` 是压缩包**声明**值，可伪造；`:137-142` 回滚分支 `if moved_library: rmtree(library) + move 回`，若原库不存在（`moved_library` 为 None）则半拷贝的新 library 残留；`:117-130` 换库顺序是"删 wal/shm → 旧库改名 → copy2 → copytree"。
- **触发场景**：构造 zip 炸弹（声明 1KB、实际解压 10GB）→ `extractall(pending)` 写满磁盘；或恢复过程中 `copytree` 抛 OSError（磁盘满/Windows 文件锁）→ 旧库已改名为 `.bak`、新 db 已 copy、新 library 半拷贝 → 回滚后残留半库目录，且 `_update_library_setting` 未执行导致设置仍指旧路径。
- **影响**：前者是可用性事故（磁盘打满，可能连带 SQLite 写失败）；后者留下不一致状态，需人工清理。
- **建议**：解压用逐成员流式写入并累计**实际**字节数、超限即中断并清空 pending（不要信任 `file_size`）；回滚时无条件 `rmtree(library)` 再按 `moved_library` 决定是否 move 回；把 `_update_library_setting` 提前到 copy 之前并在失败时改回。
- **置信度**：高（确认：`file_size` 来源与回滚逻辑；zip 炸弹为可达性推断）。

#### M5 `game_sessions` 无唯一约束，`start_game` 先查后插 → 并发可产生同一资源多条开放会话
- **证据**：`apps/backend/app/library/api/game_sessions.py:289-303`（`existing = await _open_session(...)` → 无则 `db.add(GameSessionRow(...))` + `commit`）；`app/shared/db/migrations/0057_game_sessions.sql:13-17` 只有非唯一索引 `idx_game_sessions_resource`、`idx_game_sessions_open(ended_at)`；`orm.py:392` `GameSessionRow` 无 `unique`。
- **触发场景**：双击"开始游戏"（前端防抖失败/两个窗口）或 `monitor_loop` 的 `_detect_external` 插入与手动"开始"落在同一秒 → 两条 `ended_at IS NULL` 的会话。`_close_stale` 只关最早一条 → 另一条永不结束，`duration_seconds` 按两次累计。
- **影响**：游戏时长统计虚高、永久"进行中"会话污染时间线。
- **建议**：加部分唯一索引 `CREATE UNIQUE INDEX ... ON game_sessions(resource_id) WHERE ended_at IS NULL`（SQLite 支持），并在 `start_game` 用 `INSERT ... ON CONFLICT DO UPDATE`/捕获 IntegrityError 回退到复用分支。
- **置信度**：高（确认：无约束、先查后插；并发窗口为推测但无需罕见条件）。

#### M6 `enqueue_search_after_import` 只在 worker 已运行时入队，冷启动窗口内导入永不刮削
- **证据**：`apps/backend/app/scrape/application/enqueue.py:22-26`
  ```python
  job = await create_or_reuse_job(...)
  if job.status == ScrapeJobStatus.QUEUED and worker_is_running():
      enqueue_job(job.id)
  ```
- **触发场景**：应用刚启动、worker 尚未 `start()`（或 `recover_unfinished` 尚未跑）时完成一次 VIDEO/ANIME/COMIC 导入 → job 落库为 queued，但不入内存队列；`queue.recover_unfinished()` 只在启动时跑一次（`queue.py:118-126`）。
- **影响**：该次导入的元数据刮削永久停在 queued（UI 显示"排队中"），直到下次重启或手动重试。
- **建议**：入队不依赖 `worker_is_running()`（队列本身可先于 worker 存在）；或在 worker 启动后补一次 `recover_unfinished`；`create_or_reuse_job` 记住 dedupe_key 以便补偿。
- **置信度**：中（确认：条件存在；冷启动时序为推测）。

#### M7 `KIND_COVER` 幽灵任务：恢复逻辑会入队，但全仓无生产者/消费者
- **证据**：`app/shared/tasks.py:20` 定义 `KIND_COVER = "cover"`；`:187` `for kind in (KIND_SCRAPE, KIND_COVER):` 在恢复时把它们重新入队；全仓 grep 找不到创建 cover 任务或消费该 kind 的代码。
- **触发场景**：任何历史残留/未来写入的 cover 任务在重启后被 `requeue` → tasks 行进入 queued → 无人认领 → 前端任务面板永久"排队中"，且 `reconcile_tasks` 只处理 scrape（`task_recovery.py:44-73`）不会收敛它。
- **影响**：任务列表出现永不结束的条目；`claim_task`/去重逻辑被幽灵 key 占用。
- **建议**：删除 `KIND_COVER` 或补齐生产者/消费者；恢复时只对已知可消费的 kind 入队。
- **置信度**：高（确认：无生产者无消费者）。

### Low

#### L1 `imports._execute` 的 `factory` 未绑定即使用，早退路径抛 `UnboundLocalError` 被静默
- **证据**：`app/library/api/imports.py:112` `factory = get_session_factory()` 在 try 内，`:156` `async with factory()` 在 finally 内；早退（`get_session_factory` 抛异常/更早 return）时 `factory` 未定义 → `UnboundLocalError` → 被 `:163 except Exception: logger.exception` 吞掉。
- **触发场景**：配置损坏导致 `get_session_factory()` 抛错 → 导入任务无终态、只有一条日志。
- **建议**：把 `factory = None` 初始化提到 try 之前，finally 里判空。
- **置信度**：高（确认：作用域事实）。

#### L2 `_search_channels` 串行 await 多 provider，最坏延迟线性叠加
- **证据**：`app/scrape/application/jobs.py:174-226` 逐渠道 `await provider.search(...)`（`_PER_PROVIDER_CAP=15` 只控结果数）。
- **触发场景**：漫画路由 3 渠道，mangadex 慢 10s + infra 20s + bangumi 5s → 单次搜索 35s，全在写门内（见 H2）。
- **建议**：`asyncio.gather` 并发（注意共享 session 不可并发写：先 gather 纯网络，再单 session 落库）。
- **置信度**：高（确认）。

#### L3 刮削队列无界、无内存去重
- **证据**：`app/scrape/application/queue.py` 队列无 `maxsize`；`enqueue_job` 无 key 判重（判重在 `create_or_reuse_job` 的 DB 层）。
- **触发场景**：批量导入 200 个视频 → 200 条 enqueue，单 worker 串行，任务面板/DB 中大量 queued。
- **建议**：`asyncio.Queue(maxsize=…)` + 入队前按 `dedupe_key` 去重。
- **置信度**：高（确认）。

#### L4 信封中间件重读请求体，且非 dict detail 一律压成 "error"
- **证据**：`app/shared/api_envelope.py:110-128` 在异常处理器里重读 `request.body()`；`:129-141` 非字符串 detail → `"error"`。
- **触发场景**：大 body 的 422（导入计划）+ 重读开销；任何 `HTTPException(detail={"...":...})` 都丢语义（H3 是其中最严重的一例）。
- **建议**：用 `response.body_iterator` 或 Starlette `Request` 缓存；dict detail 走白名单映射。
- **置信度**：中（确认：代码；影响程度推测）。

#### L5 `infra_comics` provider 的三个边界缺陷（新文件）
- **证据**：`apps/backend/app/scrape/application/providers/infra_comics.py`
  - `:149`、`:200` `hub = self._open()` 在 `try` 之外 → 构造失败（`from infra.platforms.comics import Comics` 的导入错误/初始化异常）逃出 provider 的 `except Exception`，会以原始异常类型上抛到 `_collect_hits`（该处仍会兜住并计入 errors，故只影响错误文案与归类）。
  - `:157` `for index, item in enumerate(payload.get("items") or [])` 未做 `isinstance(payload, dict)` 判定（`detail` 在 `:208` 判了）→ 上游返回 list 时 `AttributeError: 'list' object has no attribute 'get'`。
  - `keyword` 长度无上限，上游 `Comics.search` 有 `require_text(keyword, max_length=200)`；超长标题（漫画文件名常见）→ 上游 `InvalidParamsError` → provider 包成 `RuntimeError("infra 漫画搜索失败：keyword too long")`，错误文案中英混杂。
- **建议**：`_open` 移入 try；`payload.get` 前判 dict；`q = query.strip()[:200]` 或对超长直接返回 []。
- **置信度**：高（确认：三处读码可证）。

#### L6 E-Hentai 无 token 的 key 必然 detail 失败；nhentai `title.english` 为空时被报"缺少标题"
- **证据**：`infra_comics.py` 的 `_key` 对 ehentai 依赖 `item["raw"]["token"]`（上游 `normalize_comic` 保留 `raw`，`ehentai.json` 的 `token` 字段从 URL 提取）；`detail` 走 `gidlist=[[id, token]]`。另 `nhentai.json` detail 取 `@json:$.title.english`，该字段可为 null → `_text` 得 "" → `:213` `raise RuntimeError("infra 漫画条目缺少标题")`。
- **触发场景**：ehentai 搜索结果缺 token（规则解析未命中）→ 该条候选可选中但刮削必失败；nhentai 无英文标题的画集（日文库常见）→ 详情页报错，用户看到"缺少标题"而列表里明明有标题。
- **建议**：`_key` 对 ehentai 无 token 直接跳过（不产出候选）；detail 的标题回退链 `title → title_jpn → raw.raw.title`，仍空再报错。
- **置信度**：中（ehentai 分支确认：`_key` 实现；nhentai 为上游字段语义推断）。

---

## 3. 未提交改动专项结论（infra 漫画 provider）

**改动面**：新增 `app/scrape/application/providers/infra_comics.py`、`tests/test_infra_comics.py`；修改 `providers/__init__.py`（注册 + manifest + `_SCRAPE_ROUTES[COMIC]` → `("mangadex","infracomic","bangumi")`）、`tests/architecture_baseline.json`（+3 文件例外）、`test_bilibili_scrape.py`（COMIC 自动刮削期望）、`test_books_provider.py`（NOVEL provider 顺序含 infra）。

**结论**：
1. **正确性：可用/通过**。与上游 `D:\Project\infra\infra-platforms` 交叉核实：`Comics.search(keyword, platforms=..., page=1, page_size=10)`、`Comics.detail(platform, comic_id, **extra)` 签名一致；`aclose` 在 `finally` 中调用且上游 `Comics.aclose` 对 `JmComicAdapter` 有 None 守卫（`:140`/上游 `comics.py` 的 `aclose`）；平台白名单 `PLATFORMS`（jmcomic/ehentai/nhentai）全部是上游合法名（上游 `SOURCE_NAMES` + jmcomic adapter，mangadex 被有意排除，因本仓自带 `MangaDexProvider`）；E-Hentai token 从 `item["raw"]["token"]` 取出并以 `**extra` 传入 `detail`，与上游 `gidlist=[[id,token]]` 拼装一致；排序 `_relevance(title,q) - index*0.001` 稳定、上限 `[:10]` 与 `_PER_PROVIDER_CAP=15` 不冲突；`search` 空 query 直接返回 []，`detail` 非法 key 抛 `RuntimeError("无效 infra 漫画键")` 被 `_collect_hits` 归入 error。
2. **测试**：`tests/test_infra_comics.py` 6 项（映射/错误包装/token/key 解析/路由顺序/非法 key）全绿，覆盖了主要契约；未覆盖 L5/L6 的三个边界（`_open` 在 try 外、payload 非 dict、超长 keyword）。
3. **集成风险（需队长/安全侧复核，不在本报告定性）**：`_SCRAPE_ROUTES[COMIC].enqueue_after_import=True`（改动前即如此，但渠道从 2 个变 3 个），意味着**每次漫画导入自动向含 18+ 站点（jmcomic/ehentai/nhentai）的 3 个上游发起搜索**，无用户确认、无按站点开关（manifest 的 `resource_types` 粒度只到 COMIC）。这是既有设计被放大，不是本次新引入的机制。
4. **工程观察**：`architecture_baseline.json` 本次为 `ingest/comic_import.py`、`api/game_detect.py`、`api/game_restore.py` 三个**已存在**文件新增"允许直接 import infrastructure"的例外（+3 项），基线只增不减；与本次 provider 改动无直接关系，建议工程/架构审计确认是否应改为分层收口而非扩例外。

---

## 4. 未覆盖 / 存疑

1. **`app/ai`**：仅抽查了路由与 service 的异常出口，未逐条审 LLM 调用的超时/重试/流式取消（建议另派或下轮补）。
2. **SQLite 并发写实测**：未构造多进程/多协程压测验证 `OperationalError` 重试窗口是否足够（`0.05*(attempt+1)`，4 次 ≈ 0.5s），属"推测可能不足"。
3. **Windows 文件锁**：`remove_tree`/`copytree`/`os.replace` 在文件被占用时的失败清理只做了读码推断，未在 Windows 上实际复现（`retry`/`ignore_errors` 的具体行为未验证）。
4. **前端错误展示**：H3 依赖 `client.ts` 单点确认；未全量排查各组件是否另有对 `error.response.data` 的手工读取（若有，H3 影响面可缩小）。
5. **`monitor_loop` 其余竞态**：只审了 `start_game`/`_close_stale`/`_detect_external` 的主路径，`shutdown` 与 `sleep` 期间的取消语义未逐行核对。
6. **`app/settings` 的其它写操作**（导入设置、路径变更）只看了 `restore.py`。
7. **备份创建侧**（`backup.py`）未审，只审了恢复侧。
8. `test_books_provider.py` 把期望从 `["GoogleBooksProvider","OpenLibraryProvider"]` 改为含 `InfraNovelProvider` —— 需确认这是"测试追平既有行为"还是"路由被改过"，本报告未能从 git 历史定位（该文件 diff 只有测试，`_SCRAPE_ROUTES[NOVEL]` 无 diff）。

---

## 5. 总体结论

1. 架构分层与错误类型体系是清晰的，未发现 Blocker：session 生命周期本身正确（依赖 yield、`AsyncSession` 关闭即回滚未提交事务），不存在脏连接。
2. 真正的问题是**边界收口**：导入池的协程生命周期（H1）、后台写门与网络 I/O 的耦合（H2）、业务错误语义在信封→前端链路上的丢失（H3），三者都属"局部实现正确、组合行为错误"。
3. 刮削/任务子系统在"取消 + 恢复 + 重试"三者的状态机交叉处缺少终态守卫（M1/M2/M7），是下次迭代最值得优先补的测试面。
4. 未提交的 infra 漫画 provider 质量达标，风险主要在"漫画导入即自动搜索 18+ 站点"这一既有策略被扩面，建议交安全/隐私审计定性。
5. 建议修复顺序：H1 → H3 → M5 → H2 → M1/M2（H1 会造成数据与状态不一致，H3 是用户可见的功能性缺陷，两者成本都低）。
