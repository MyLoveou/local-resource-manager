# API 清单与能力证据

> 用途：回答「某个能力对应哪些 HTTP 端点、当前状态、证据在哪」。只列**已实现**路由；状态三档：**可用** / **有条件可用** / **未落地**（附限制）。推测不写。
> 口径：路径为挂载后的完整 URL；`证据` 列给 router 位置与覆盖测试名（`tests/<file>` 或 `tests/<file>::<test>`）。未列测试只表示未逐条核对，不等于无测试。
> 生成依据：`apps/backend/.venv/Scripts/python -c "from app.main import app; print(len(app.openapi()['paths']))"` → **222 paths**（2026-12-12 工作树，含本批未提交修复）。
> 契约门禁：`apps/backend/tests/test_http_contract.py`（无双 `/library` 前缀、B1 三端点、前端字面路径 ⊆ OpenAPI）；CI `backend-contract` job 运行 `tests/test_http_contract*.py`（`.github/workflows/check.yml:124`）。

## 一、能力 → 端点 → 证据

| 能力 | 代表端点（完整路径） | 状态 | 证据（路由 / 测试） | 备注与限制 |
|---|---|---|---|---|
| 资源浏览 / 首页 | `GET /library/resources`、`/library/overview`、`/library/home` | 可用 | `library/api/resources.py:62`、`overview.py:11`、`home.py:12`；`test_library_workspace.py`、`test_library_search_sort.py` | 分页、筛选、跨类型、首页聚合 |
| 资源详情 / 批量 / 封面 | `GET /library/resources/{id}`、`POST /library/resources/batch`、`POST /{id}/cover` | 可用 | `resources.py:200`、`:156`、`:213`；`test_batch_tag_export.py`、`test_library_covers.py` | |
| 原始文件内容 | `GET /library/resources/{id}/content`、`/{id}/files/{fid}/content` | 可用（含隐私守卫） | `resources.py:169`、`:184`；`repositories_resources.py:377` `is_visible()`；`test_privacy_content_gate.py::test_locked_content_is_404_and_unlocked_is_200` | 锁定态返回与「文件不存在」同文案 404；媒体签名先验证再判可见 |
| 音频播放 | `GET /library/resources/{rid}/files/{fid}/audio/{index}` | 可用 | `library/api/audio.py:65`；`test_audio_tracks.py` | |
| 音频歌词 | `GET /library/resources/{rid}/lyrics` | **可用（B1 修复后）** | `library/api/lyrics.py:116`；`test_lyrics.py`、`test_http_contract.py::test_b1_endpoints_mounted_once_under_library` | 修复前实际挂载为 `/library/library/resources/...`，运行时 404 |
| 小说阅读 / 进度 / 标注 | `GET /library/resources/{rid}/novel`、`/novel/progress`、`/novel/annotations`、`/pdf-annotations` | 可用 | `novels.py:97`、`novel_progress.py:27`、`novel_annotations.py:64`、`:213`；`test_novels.py`、`test_novel_reader.py`、`test_novel_annotations.py`、`test_pdf_annotations.py` | EPUB/PDF/MOBI/AZW3/TXT |
| 扫描版 PDF OCR | `POST /library/novel/ocr`；`GET /library/novel/ocr/tasks/{id}`；`GET /library/novel/ocr/engine` | 可用 | `library/api/novel_ocr.py`（`prefix='/novel/ocr'`）、`library/application/ocr.py`、`pdf_ocr.py`、`ocr_jobs.py`；`test_novel_ocr.py`、`test_pdf_ocr.py`、`test_ocr_engine.py`、`test_ocr_jobs.py`、`test_http_contract.py::test_b1_endpoints_mounted_once_under_library` | 后台任务 + `novel_ocr_cache` sha256 缓存；自动阅读与手动提取统一走内置 RapidOCR，语言仅 `chi_sim` / `eng`；`psm` 仅兼容保留；真实扫描件准确率未评估 |
| 漫画阅读 / 章节 / 书签 | `GET /library/resources/{rid}/comic`、`/comic/chapters`、`/comic/bookmarks` | 可用 | `comics.py:193`、`:284`、`:238`；`test_comics.py`、`test_comic_archive.py` | |
| 隐私库 | `GET /library/privacy`；`POST /privacy/password`、`/unlock`、`/lock` | 可用 | `privacy.py:24`、`:30`、`:39`、`:48`；`privacy_gate.py`；`test_privacy_vault.py`、`test_privacy_content_gate.py` | 5 次/30s 退避；未配置与密码错返回同一 403；`lock()` 不重置退避 |
| 导入 | `POST /library/imports/preview`、`/preview/{draft_id}`、`/library/imports`、`GET /imports/{job_id}` | 可用（短事务） | `imports.py:186`、`:213`、`:293`、`:347`；`test_import_preview.py`、`test_import_execution.py`、`test_import_short_transaction.py` | 复制/probe 在事务外，失败取消兄弟任务并清理暂存 |
| 合集 | `GET/POST /library/collections`、`/collections/{id}/items` | 可用 | `collections.py:37`、`:42`、`:75`；`test_library_workspace.py`、`test_batch_tag_export.py` | |
| 人物 / 角色 / 作者 | `/library/persons`、`/library/characters`、`/library/authors` | 可用 | `persons.py:26`、`characters.py:28`、`authors.py:49`；`test_persons.py`、`test_characters.py`、`test_authors.py`、`test_person_profiles.py` | |
| 系列 / 剧集 | `POST /library/resources/{rid}/episodes`、`/episodes/{eid}/files` | 可用 | `episode_edit.py:44`、`episode_files.py:92`；`test_episode_edit.py`、`test_episode_files.py`、`test_episode_batch.py` | |
| 书签 | `GET /library/bookmarks`、`/bookmarks/folders` | 可用 | `bookmarks.py:133`、`:138`；`test_bookmarks.py` | Netscape HTML/JSON、Chrome/Edge/Firefox 导入 |
| 照片 / 时间线 | `GET /library/photos/timeline`、`POST /library/photos/backfill` | 可用 | `photos.py:26`、`:107`；`test_photo_timeline.py`、`test_photos_timeline_pagination.py` | keyset 分页 |
| 保存视图 | `GET/POST /library/saved-views` | 可用 | `saved_views.py:22`、`:42`；`test_photo_timeline.py` | 时间线/地图规则共用 |
| 时间线备注 | `/library/timeline-notes` | 可用 | `timeline_notes.py:27`、`:36`；`test_timeline_notes.py` | |
| 工作目录 | `GET /library/resources/{id}/tree`、`/work-config`、`POST /library/work-directories` | 可用 | `workbench.py:116`、`:167`、`:212`；`test_workbench.py` | 只登记路径，不复制不扫描 |
| 游戏 | `/library/resources/{rid}/game-config`、`/game-saves`、`/game-sessions` | 可用 | `game_saves.py:130`、`:286`、`game_sessions.py:248`；`test_game_saves.py`、`test_game_sessions.py` | |
| 库健康 | `GET /library/health`、`/health/issues/{key}`、`POST /health/fix`、`/health/reprocess` | 可用 | `health.py:83`、`:296`、`:432`、`health_deep.py:51`；`test_library_health.py`、`test_health_fix.py`、`test_health_deep.py` | |
| AI 检索 / 助手 | `/ai/status`、`/ai/images/{rid}`、`/ai/assistant/chat`、`/assistant/stream` | 可用 | `ai/api/router.py:51`、`:71`、`ai/api/assistant.py:66`、`:79`、`:94`；`test_ai_search.py`、`test_ai_assistant_api.py`、`test_ai_assistant.py` | 未配置模型时入口隐藏 |
| 刮削任务 | `POST /scrape/jobs`、`GET /scrape/jobs/{id}`、`/candidates`、`POST /select`、`/scrape/health` | 可用（需网络） | `scrape/api/router.py:39`、`:66`、`:74`、`:82`、`:30`；`test_scrape_jobs.py`、`test_scrape_queue_contract.py`、`test_scrape_timeout.py`、`test_scrape_provider_parse.py` | 默认 total 60s / connect 10s（`SCRAPE_HTTP_TIMEOUT` 可覆盖）；业务超时 120s（`SCRAPE_JOB_TIMEOUT`，0 关闭） |
| infra 漫画多源 | 经 `POST /scrape/jobs`（provider `infra`/`infracomic`） | **有条件可用** | `providers/infra_comics.py`、`providers/infra_novels.py`；`apps/backend/vendor/infra/*.whl`、`requirements.lock`、`packaging/backend.spec`、`scripts/verify-release.mjs --check-infra`；`test_infra_comics.py`（6 passed，t16）、`test_infra_novels.py` | 代码 + 冻结后端打包链路已修（`--check-infra` 通过）；**electron-builder 新安装包未重出**，旧 0.4.4 包实测缺渠道（`verify-release` exit 1）。不得写「发布包已实测」 |
| 设置 | `/settings`、`/settings/scrape`、`/settings/consume`、`/settings/backup` | 可用 | `settings/api/router.py:55`、`:61`、`:72`、`:80`；`test_settings.py` | |
| 任务中心 | `GET /tasks`、`POST /tasks/{id}/cancel`、`/retry` | 可用 | `tasks_api/router.py:104`、`:133`、`:152`；`test_tasks.py` | 聚合 library/scrape/settings 任务 |
| 提示词 | `/prompts/library`、`/prompts/saves` | 可用 | `prompts/api/router.py:71`、`:90`、`:96`、`:110`；`test_prompts.py` | |
| 追更 | `GET /library/following` | 可用 | `following.py:16`；`test_following.py` | |
| 分类 / 标签 / 待办 | `/library/categories`、`/library/tags`、`/resources/{id}/todos` | 可用 | `categories.py:26`、`tags.py:12`、`todos.py:13`；`test_library_types.py` | |

## 二、端点分组统计（按 OpenAPI tag 的操作数，非路径数）

| tag | 操作数 | tag | 操作数 |
|---|---|---|---|
| ai | 41 | library-collections | 13 |
| library | 31 | library-persons | 10 |
| （无 tag） | 27 | library-suggestions / workbench / characters / franchises / games | 各 8 |
| prompts | 23 | library-timeline-notes | 7 |
| library-resources / library-series-assets | 各 16 | library-photos / saved-views | 各 5 |
| bookmarks | 15 | library-imports / categories / privacy / episode-files / authors / game-sessions | 各 4 |

> 完整 222 paths 可用上述 OpenAPI 命令导出；本文按「能力」聚合，不逐条复制全部路径（避免与代码漂移）。

## 三、口径校正（审查发现的实测偏差）

| 项 | 旧口径 | 本次实测口径 | 证据 |
|---|---|---|---|
| SQL 迁移数量 | 151（含 `dist` 打包副本） | `apps/backend/app/shared/db/migrations/*.sql` = **79**（批 2 新增 0078/0079/0080）；`dist` 另有 75 个未重建副本，151 = 原 76 + 75 | `ls apps/backend/app/shared/db/migrations/*.sql \| wc -l`；`00-总览.md` 复核段 |
| 外键缺最左索引 | 18 列 | 基线 **21 条真缺口**（29 含 rowid 别名；84 张表）；0078 补 16 + 0080 补 5，`tests/test_fk_indexes.py` 全库枚举断言 | `docs/reviews/2026-12-12-audit/13-batch2-f11-rerun.md` |
| 后端大文件行数 | 1001 / 868 / 1279 / 853 | 审查基线（修复前）**1000 / 745 / 1255 / 773**；当前工作树（含本批修复）1000 / 745 / **1267** / **853** | `wc -l`：`ai/application/service.py`、`library/application/use_cases.py`、`library/infrastructure/repositories_resources.py`、`library/application/import_service.py` |

## 四、已知缺口（不在本清单「可用」范围内）

- **OCR 准确率未评估**：PDF OCR 已后台化并缓存（`ocr_jobs.py`），但真实扫描件的识别质量/速度没有标注样本结论。
- **infra 新安装包未实测**：冻结后端已通过 `--check-infra`，`electron-builder` 未重出安装包（t16 未验证①）。
- **e2e 未在 windows-latest 实跑**：nightly 已接 `pnpm --filter desktop test:e2e`，但 Electron 会话未在 CI 实际验证（t14 未验证）。
- **未联网**：所有 provider（TMDB/Bangumi/JavBus/MangaDex/infra 等）只验证了代码路径与解析单测，未验证真实站点可用性。

## 五、前端分层门禁覆盖（F13 子集，2026-12-12）

`apps/desktop/scripts/check-import-boundaries.mjs`（`pnpm check:import-boundaries`，已挂在 `pnpm check:desktop` → CI `check.yml` 与 nightly/release）：

| 层 | 禁止依赖 | 基线 |
|---|---|---|
| `views/`、`components/`、`ui/` | `@/infrastructure/**`、`@/application/stores/**` | 存量 41 文件 / 87 条，仅此层可豁免 |
| `domain/` | `@/infrastructure/**`、`@/application/**` | 不可写基线（新增即失败） |
| `infrastructure/` | `@/application/**` | 不可写基线（新增即失败） |

本批已清零 domain→infrastructure（`domain/prompts/settings.ts` 删除、`transfer.ts` 改端口注入）与 infrastructure→stores（`infrastructure/consume/*` 迁至 `application/consume/`）。hooks 层仍是 HTTP 收口层，未纳入规则。

剩余长期债：后端 `library/api` 层 33 个文件仍直接 import `infrastructure`（F13 后端半），按总览标注「长期」继续挂账，不在本批范围。
