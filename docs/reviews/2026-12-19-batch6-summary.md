# 2026-12-19 批 6：恢复内存有界 + 漫画阅读深度 + 游戏备份深度 + 识别建议「全部」

> 基线：`0ae87cf`（刮削启动补偿只做一次）。本批实现：① 恢复队列 O(batch) 内存；
> ② 漫画自动拆章/页级笔记/卷封面/合集连读；③ 游戏备份 staging 回滚/进度取消/退出后+定时/保留配置；
> ④ 游戏识别建议「全部添加」「全部采用」。外部依赖项（E-Hentai selector、CBR 需 UnRAR）未动。

## 1. 刮削启动补偿：游标分批 + 有界队列

- `ScrapeRepository.max_job_id()` 固定启动快照上界；`list_unfinished_ids(after_id, limit=200, max_id)` keyset 升序。
- `recover_unfinished`：每批 ≤200 → put_nowait → `await queue.join()` 等该批消费后再读下一批；队列峰值 O(batch)。
- `_worker_main` 先 `create_task(_worker_loop())` 再补捞（否则 join 无人消费死锁）；取消时 cancel + gather 子任务。
- 不漏不重：快照内 id 严格递增每个只入队一次；快照后新 job 由 API 直接入队。
- 新 `tests/test_scrape_recovery_batch.py`（10）：450 id 分 200/200/50、峰值 200、每批消费后才查询、快照外新 id、边界/空表/仅终态/取消清理/真实 SQLite。队列相关 5 文件 48 passed。

## 2. 漫画阅读深度（`comic-reading-depth`）

文档：`docs/requirements/features/comic-reading-depth/{需求,设计,实现方案}.md`；更新 `by-type/comic.md`。
迁移 `0082_comic_reading_depth.sql`：`comic_page_sources(resource_id, page_index, name)`、`comic_volume_covers(resource_id, volume, file_id)`。

### 自动拆章
- 导入保留原始页名：目录用 `relative_to(root)`；压缩包解包写 `.comic-sources.json` 原成员名，页仍 `001.ext`；新导入排序改相对路径自然序（多章目录不交错）。旧库无页名时可从 `resources.extra.importSourcePath` 懒恢复（目录/压缩包只读成员名）。
- `POST /library/resources/{rid}/comic/chapters/auto-split` body `{chunkSize?:1..1000}` → `{mode: chapters|fallback|none, reason, detected, created, skipped, pages, chapters, volumeCovers}`。
- 纯算法 `detect_chapters`：第X话/話/章/回/卷（中文数字）、Chapter/Chap/Ch/EP、Vol/Volume、纯数字目录、文件名标记、反斜杠成员名；卷内章节 key 带卷避免撞号。顺序冲突返回 `order_conflict` 不误拆；与已有（含手动）章节重叠一律跳过、不删不改、幂等；无法识别原因 no_markers/no_source_names/order_conflict，带 `chunkSize` 走等分兜底。
- 前端章节面板（`ComicChapterPanel`）加「每 N 页」+「自动拆章」+ 结果/提示。
- 测试 `test_comic_chapters.py` 14、`test_comic_archive.py` 4。

### 页级笔记
- `PATCH /library/resources/{rid}/comic/bookmarks/{bookmarkId}` body `{note: string|null}`（trim + 200 字截断，404 语义）。
- POST upsert 改为「显式带 note 才写；省略 note 冲突时保留旧 note；显式 null/空白清空」，兼容旧行为。
- 前端 `ComicBookmarkPanel`：当前页笔记 textarea + 保存/清空；书签列表展示 note、行内编辑/清空/删除；按 id/page 去重。测试 `test_comic_depth.py` 13。

### 卷封面
- GET comic 增加 `volumeCovers:[{volume,page,fileId,explicit}]`；无显式行默认=该卷最早章节起始页。
- `PUT /library/resources/{rid}/comic/volume-covers/{volume}` `{page}`；DELETE 恢复默认。校验卷存在、页码范围。
- 前端章节面板按卷分组显示缩略图，卷头「设为卷封面」(当前页)/「恢复默认」(仅 explicit)；不动 resources.cover_path。

### 合集级连续阅读
- 不新增后端接口：URL `#/read/comic/:id?collection=<id>`；`useComicCollectionReader` 用既有 GET collections/{id}/items，过滤 type=comic、保序去重。
- 合集详情页 `CollectionDetail` 加「连续阅读漫画（N）」按钮；阅读器顶部条显示「合集连读 · 第 i/N 本」、下一本、返回合集、末本提示；读完本书（末页 primary 且已读完）才进下一本；非漫画成员跳过。纯函数 `comicReading.ts`/`comicCollection.ts` + 10 测试。

## 3. 游戏备份深度（`game-backup-depth`）

文档：`docs/requirements/features/game-backup-depth/{需求,设计,实现方案}.md`。未新增迁移（任务内存注册；设置存既有 KEY_SYSTEM）。

### 恢复 staging / 事务回滚（`game_backup_engine.py`）
- 解压到目标同父目录 `.<name>.restore-stage-<tx>`（同卷 rename）；全部成功后逐根替换（原内容先移 `.<name>.restore-old-<tx>`）；失败逆序回滚并清理 staging。
- 流式实际字节 ≤2GB；超成员数/路径穿越/重叠 savePaths 拒绝且原存档不动。旧同步 restore 也走同一引擎；`_MAX_FILES/_MAX_BYTES` patch 入口兼容。
- 目录型 savePath 是**快照替换**（备份后新增文件会被移除）；文件型按文件替换。
- Windows 锁：rename 失败 → 回滚并报可读原因；回滚自身失败保留 `.restore-old-*` 并在错误里给路径。

### 进度 / 取消（`game_backup_jobs.py` 等）
- 内存 OrderedDict + RLock + 每任务 threading.Event + daemon 线程；DTO `game_backup_job_models.py`。
- 新 API：POST `…/game-saves/backup-jobs`、POST `…/game-saves/{name}/restore-jobs`、GET `…/game-backup-jobs`、GET `…/game-backup-jobs/{jobId}`、POST `…/game-backup-jobs/{jobId}/cancel`。字段 state/phase/processedFiles/totalFiles/processedBytes/totalBytes/error/cancelRequested/backup/restoredFiles/preRestoreBackup。
- 同资源同时只允许一个活动任务（新任务/同步 backup/restore/delete/launch 都 409）；旧同步 API 保留。zip 先写 `.part` 再 rename；取消在 scanning/archiving/extracting 每块检查；commit 开始后不可中断（state=succeeded, cancelRequested=true，UI 以 state 为准）。
- 前端 `GameBackupProgress.vue` + `useGameSaves` 600ms 轮询，终态 toast 并刷新列表；重开面板接续活动任务。

### 退出后 + 定时自动备份
- `game_sessions.poll_once(on_closed=cb)` 提交关闭后回调；`monitor_tick(factory, now)` 顺序：外部启动检测→会话轮询→退出后备份→定时备份；`monitor_loop` 每 20s。
- autoBackup=true：退出 `auto-exit-<ts>.zip`；定时 `auto-interval-<ts>.zip`（距上次尝试/最新 auto-* mtime < N 分钟不触发，失败不每拍重试；N=0 关闭，默认 30）。有活动任务冲突跳过。失败 state=failed+error+logger.warning，信息栏「最近自动备份」显示三态/原因。
- 手动 stop 计时不触发退出备份；launch 前备份仍是旧同步行为但读新保留设置。

### 保留份数/间隔 UI
- `settings.system` 新增 `gameBackupKeep`（1–100 默认 20）、`gameBackupIntervalMinutes`（0–1440 默认 30）→ 存 `game_backup_keep` / `game_backup_interval_minutes`；读写钳制、损坏值回落默认；只改路径的 PATCH 保留两项。
- 新 `SettingsModal/GameBackupSettings.vue` 挂 SystemPathsPanel（设置→系统）；`useSettingsSave.saveGameBackupSettings()`。
- 测试 `test_game_backup_depth.py` 24：staging 成功/替换失败回滚/实际上限/取消/重叠、进度与取消、并发 409、退出触发轮转/空目录失败记录、定时到点/未到/0 关闭、设置钳制/保留等。

## 4. 识别建议「全部添加 / 全部采用」

- `GameDetectionHints.vue`：存档建议 >1 时显示「全部添加」；启动项建议 >1 时显示「全部采用」；新增 emits `adopt-all-save-paths` / `adopt-all-launches`。
- `GameSavePanel.vue`：`adoptAllSavePaths()` → `addSavePaths(saveSuggestions.map(path))`（走 merge 去重/≤10 上限）；`adoptAllLaunches()` 逐条 adoptLaunch（按 path 去重）。
- 新 i18n：`gameAdoptAllSavePaths`「全部添加」/ `gameAdoptAllLaunches`「全部采用」（en Add all / Use all）。

## 5. 集成验证

- `pnpm check:desktop` exit 0：**181 tests / 181 pass**、typecheck/lint、encoding、i18n-usage、i18n-auto、design-tokens、file-size、sfc、import-boundaries、`openapi:check` OK（18,071 行）。
- `pnpm -C apps/desktop build` exit 0。
- 后端全量（集成后）：**1066 passed, 1 skipped, 90 subtests passed**（721.77s，17 warnings 为既有 aiosqlite 线程提示）。
- Electron 冒烟（2026-12-19 02:10 重启，迁移快照 `library-20261219-021005.db`）：启动正常；进入漫画库列表正常（sample-test 漫画可见）；未做完新阅读器/备份进度的整套交互手验（代码由 typecheck/build/组件接入 + 单测覆盖）。
- 测试环境注意：漫画全量首次 1064 跑到 1 个 `test_architecture_boundaries` 偶发失败，来自并行 agent 改文件中；集成后全量 1066 通过。

## 6. 仍未做 / 外部依赖 / 已知取舍

- **E-Hentai 搜索 selector**（infra 上游 `table.itr`）仍依赖上游；未改 vendor wheel。
- **CBR/RAR** 仍需外部 UnRAR（未内置）。
- 游戏备份：任务历史在内存（重启丢失）；硬杀可能残留 `.part`；目录型存档恢复为快照替换（会删备份后新增文件）——在设计/需求已写明；未做跨游戏并发限流、增量/去重/加密、系统通知。
- 漫画自动拆章是**用户触发**（不自动在导入时建章）；无法识别时给原因/等分兜底；旧库懒恢复依赖 importSourcePath 仍存在。卷封面是显式指定或默认首章首图，不影响资源主封面。
- `recover_unfinished` 的 `queue.join()` 会等期间 API 新入队任务（只推迟后续批次，不死锁）；极端并发窗口 API 提交 job 后 re-enqueue 前被快照扫到仍可能重复 id（`_run_job` 幂等且不 sleep，兜底）。
