# 批 2 独立验收（t21–t27 + 附带 t29）

- 验收人：verifier（独立复核员，非实现者）
- 时间：2026-12-12 18:15–18:40
- 方式：只读共享工作树。逐项读 diff / 新文件 → 亲自复跑定向命令 → 关键行为自建最小复现（脚本一律放仓库外 `%TEMP%/verify28/`，未改源码、未改测试、未 commit、未起常驻服务）。
- 判定口径：**PASS**（行为与自述一致且有独立证据）/ **PARTIAL**（主路径成立，但覆盖面或断言弱于自述）/ **FAIL**（行为不成立或未达验收标准）。
- 全量基线：后端 `935 passed / 1 skipped / 25 subtests / 571.13s`；前端 `typecheck 0 / lint 0 / test 84 passed / build 0`；`gen-api-types --check` → `[openapi] OK：类型声明与后端一致（17510 行）`。

## 1. 结论速览

| 项 | 内容 | 判定 | 一句话 |
|---|---|---|---|
| t21 | F8 扫描版 PDF OCR 后台化 + 进度 + sha256 缓存 | **PASS** | 请求 17ms 返回 queued，后台 1.5s 完成、进度 3/3 100%，二次调用 `cached=True`/`task_id=None`；小说读取路径已无同步 OCR |
| t22 | F11 外键最左索引 + auto_index 增量 | **PARTIAL** | 16 条索引真实存在、水位门控实测有效；但基线实测 **28 个**外键子列缺最左索引（非自述的 16 个），修后仍剩 **13 个**，恰好包含 04-H4 实测所用的 `ai_index_version_attributes.resource_id` |
| t23 | F12 runCommand 白名单 + CORS 文档纠偏 | **PASS** | 白名单在 IPC 路径上生效并实测拒绝 powershell/相对路径/`--script`/无占位符；文档已纠正 |
| t24 | F14 导出完整性/进度 + F18 409 detail | **PASS** | 20 条导出测试覆盖 extras/剧集/幂等/取消清理；`_detail_message` 保住 dict detail；端点已进 OpenAPI 与 d.ts |
| t25 | F16 对比度 + 键盘多选 + R6 入口 chunk | **PASS** | 我自己算的对比度：亮色最低 4.859、暗色最低 4.983；选中意图单一函数接入两处；入口 6,143.84 → 2,957.93 kB |
| t26 | F17 application 去 fastapi + R3/R4/R5 | **PASS（R4 记 PARTIAL）** | `app/*/application` fastapi 命中 0、门禁真扫全层；R4 三个具名测试文件已干净，但全量仍出 `Event loop is closed` 线程警告 |
| t27 | R7 check-infra 源码态标记 + R8 文档声明 | **PASS** | 源码态 `editable:true` + warnings，冻结包 `editable:false / ok:true / 5 渠道 true`；facts/00-总览/release-and-quality 已落 |
| t28-5 | api-schema.d.ts 串味检查 | **PASS** | 新增路径只有 4 条（ocr tasks、retry、export progress/cancel），无半成品契约 |

**没有 FAIL，没有阻塞项**；唯一需要返工的是 F11 的覆盖范围与其测试口径（见 §3.1）。

## 2. 逐项核实

### 2.1 t21 F8 · 扫描版 PDF OCR 后台化

自述要点：POST 立即返回 `{taskId,state,...}`；进度落 `tasks` 表；sha256 缓存复用；`/resources/{id}/novel` 不再同步 OCR。

| 核实点 | 判定 | 证据 |
|---|---|---|
| 请求是否真的不阻塞 | ✅ | 自建复现（`ocr_jobs.ensure_job`，把引擎换成 sleep 1.5s 的假实现）：**17ms 返回**，`task_id=63a2…` `state=queued` `cached=False`；断言 `dt<0.5s` 通过 |
| 进度是否可轮询 | ✅ | 同上脚本轮询 `job_state`：最终 `state=done done/total=3 3 percent=100.0 cached=False`；镜像协程 0.4s 间隔见 `ocr_jobs.py:PROGRESS_INTERVAL_SECONDS` |
| 缓存是否真复用 | ✅ | 第二次 `ensure_job` 返回 `{task_id: None, state: 'done', cached: True}`、`pages` 3 页；缓存键 = resource+sha256+engine+language/psm/max_pages（`ocr_jobs.py:cache_params/_dedupe_key`） |
| 小说读取路径是否还同步 OCR | ✅ | `api/novels.py:129-166`：`_read_clean_book` 抛 `NeedsOcr` → 查 pdf-image 缓存 → 命中则 `book_from_pages`，否则 `ensure_job` + 返回 `chapters=[]` + `ocr=_ocr_state(job)`；全仓 `allow_ocr=False` 只出现在 docstring，内联 `ocr_pdf_pages` 仅在 `allow_ocr=True` 分支（`novels.py:344-349`） |
| 测试 | ✅ | `tests/test_ocr_jobs.py` 等三文件 **16 passed / 17.68s**；六个用例名覆盖成功/部分失败/重复/缓存/重试/降级 |

备注（低）：部分页失败结果只存进程内 `_partial`（上限 16，`MAX_PARTIAL_RESULTS`），进程重启后前端只会看到 `interrupted`——已有 tasks 恢复机制兜底，属可接受取舍，自述未明说。

### 2.2 t22 F11 · 外键最左索引 + auto_index 增量 —— **PARTIAL**

**(a) 索引确实建成并生效** ✅

- `0078_fk_leftmost_indexes.sql` 存在，迁移后 `PRAGMA index_list` 实查 16/16 索引在；`tests/test_fk_indexes.py` 4 条通过。
- 级联删除收益复现（临时库 100k 行 `ai_index_version_attributes`）：建索引后 `EQP → SEARCH … USING COVERING INDEX idx_ai_index_version_attributes_resource`、删除单资源 **0.6–0.8ms**；不建索引 **7.1–12.1ms**。趋势与 04-H4 的 50× 同向。

**(b) 覆盖范围不足，且自述计数与实测不符** ❌

我用「遍历全部表 `PRAGMA foreign_key_list` × `PRAGMA index_list/index_info` 求最左列」独立枚举（脚本 `verify28/fk2.py`、`verify28/base.py`）：

| 时点 | 缺最左索引的外键子列 |
|---|---|
| 基线（去掉 0078/0079，76 脚本） | **28** |
| 批 2 之后（78 脚本） | **13** |

→ t22 自述「实测只有 16 个」与 04-H4 自述「18 个」都不等于 28；16 条只是「本轮被点名的 16 个」，不是全量。

修后仍缺（13 个，全部 `NO ACTION`，删除父行同样要扫子表）：

```
resource_tags.tag_id · ai_vectors.resource_id · ai_hashes.resource_id · ai_documents.resource_id
playback_progress.file_id · ai_index_version_vectors.resource_id
ai_index_version_attributes.resource_id · ai_index_version_hashes.resource_id
ai_subtitle_sources.track_id · novel_rule_hits.rule_id · novel_progress.resource_id
comic_progress.resource_id · person_profiles.person_id
```

其中 **`ai_index_version_attributes` 正是 04-H4 量化所用的表**（PK 为 `(version_id, resource_id, feature)`，`resource_id` 非最左列，`0046_ai_index_rollback.sql:4-13`）——即「删除单个资源 174–303ms」那个场景在当前工作树上并没有被修掉，按 100k 行实测 7–12ms/删除，外推到 100 万行仍是同一量级。

**(c) 测试口径被放宽（必须点名）**

`tests/test_fk_indexes.py:1` 的 docstring 写「所有外键子列都能走索引（无 SCAN）」，但用例只断言脚本里硬编码的 16 条 `EXPECTED` 存在——**断言对象=实现对象**，不会发现第 17 个漏项。这是典型的「绿但未达验收标准」。建议把用例改为全量枚举断言（就是上面那段 SQL 逻辑），并补齐剩余 13 条（新增 0080，派生列另议）。

**(d) auto_index 增量门控** ✅

- `main.py:_auto_index_tick` 先 `scan_needed` 再干活、`jobs.has_active()` 时不推进水位（避免任务期间新图永不入索引），`mark_scanned` 只在真扫后调用——与自述一致。
- 复现：空库 `scan_needed → (True, sig)`，`mark_scanned` 后再次 `scan_needed → False`。
- `tests/test_ai_scan_state.py` 6 条 + `test_fk_indexes.py` 4 条通过；`test_db_migration_transaction.py` 已改动态断言（78）。

### 2.3 t23 F12 · runCommand 白名单 ✅

- 接线：`shellOpen.ts:11` 引入、`:199` `parseCommandTemplate(body?.template)` 后才解析目标文件、`:87` 新增 `commandNotAllowed` 文案。
- 直接探针（`node --experimental-strip-types` 直调真实模块，非读自述）：

```
"mpv {path}"                      -> ok:true  exe=mpv
"vlc --fullscreen {path}"         -> ok:true
"cmd.exe /c calc"                 -> ok:false missingPlaceholder
"powershell -Command {path}"      -> ok:false notAllowed
"mpv.exe --script={path}"         -> ok:false badArgument
"..\evil.exe {path}"              -> ok:false notAllowed
"C:\Program Files\mpv\mpv.exe {path}" -> ok:false notAllowed
```

- `pnpm test` 84 passed（含 `commandAllowlist.test.ts` 15 例）。
- 文档：`docs/经验总结/05-CORS跨域配置.md` 已重写（无 `allow_origins=["*"]`，改为 `file_origin.py` 逐请求判定，验证段含 dev/null 三种期望）；`24-桌面端分层与模块封装.md:192-194` 补了白名单说明。

备注（低，UX）：含空格的绝对路径（`C:\Program Files\...`）现在一律拒绝——t23 已自述「旧实现同样打不开」，但产品文案只提示「不在允许列表」，用户容易误以为程序不支持；建议提示里补一句「含空格的路径请改用系统默认」。

### 2.4 t24 F14 + F18 ✅

- 导出完整性：`tests/test_collection_export.py` **20 passed / 3.26s**，含 `test_expands_primary_episode_and_extra`（`S01E002`/`extra01`/`extra02` 命名）、`test_copies_all_files_with_progress`、`test_second_run_is_idempotent`（第二次 `exported=0 existing=1`）、`test_changed_source_overwrites_atomically`、`test_cancel_cleans_only_files_created_by_this_run`、`test_copy_atomic_leaves_no_part_file_on_cancel`。
- 端点：`api/collections.py` 新增 `GET /{id}/export/progress`、`POST /{id}/export/cancel`，docstring 写明 409 `code=export_running|export_not_running`；OpenAPI 实查两条路径均在，d.ts 同步。
- F18：`api_envelope.py:_detail_message`（dict detail 整体进 `data`，`message` 依次取 `message`→`code`→兜底）；`http_exception_handler` 与中间件两条路径都改用它；`tests/test_api_envelope.py` 11 条含 `test_dict_detail_message_falls_back_to_code`、`test_app_error_dict_detail_preserved`、`test_middleware_wraps_raw_dict_detail`。
- 前端：`useCollectionDetail.ts` 有 `collectionExportProgress/cancelCollectionExport` + `startProgressPolling`。

备注（低）：409 的**端点级**行为（`export_running` / `export_not_running`）没有专门用例，只有 envelope 层单测 + `export_progress` 单测；建议补 2 条 API 用例。

### 2.5 t25 F16 + 键盘多选 + R6 ✅

- 对比度（我自己按 WCAG 公式算，取 worst over bg/bg-raised/bg-muted）：亮色 `text-muted #68645b 4.859`、`accent/warning #8c5918 4.866`、`danger 4.901`、`success 4.867`、`primary 5.059`、`text 14.045`；暗色最低 `danger 4.983`，其余 ≥6.2。**全部 ≥4.5**，与自述数值一致（4.441→4.859、3.681→4.866）。
- 键盘多选：`domain/selectionIntent.ts` 单一决策函数，接入 `useResourceBrowserActions.ts:91` 与 `useCollectionDetail.ts:160`；`selectionIntent.test.ts` 4 例在全量 84 中通过。
- R6：`pnpm build` 入口 `index-muE9x3HB.js **2,957.93 kB**`（基线 6,143.84 kB，-51.9%）。
- 残留（t25 已如实记录，我复核成立）：`main.ts:14` `import VueVideoPlayer from 'vue-video-player'` + `:45` `app.use(VueVideoPlayer)`，但全仓 `.vue` 无任何使用（`grep vue-video-player` 仅 main.ts + css `main.ts:13`）→ 入口仍背着约 1.76MB 死重，属「低风险但白给」。

### 2.6 t26 F17 + R3/R4/R5 ✅（R4 记 PARTIAL）

- F17：`grep -rn fastapi app/*/application/` **0 命中**；门禁 `test_architecture_boundaries.py:61-73` 用 `glob("*/application")` 扫全层（不只 library），`-k "fastapi or application" 1 passed`；`AppError` 在 `main.py` 注册 `app_error_handler`（`shared/api_envelope.py`），公开状态码未变。
- R3：`queue.py` `SCRAPE_JOB_TIMEOUT` 走 `_env_int` 容错（全量 935 passed 覆盖）。
- R4 **PARTIAL**：三个具名文件在 `-W error::pytest.PytestUnhandledThreadExceptionWarning` 下干净（`test_person_profiles + test_auth + test_photo_bursts` → **29 passed / 12.74s**）；但**全量跑仍出 `RuntimeError: Event loop is closed` 的 PytestUnhandledThreadExceptionWarning**（全量 17 条 warning 中含该 traceback，来源不在上述三文件）。属低危残留，建议后续用 `-W error::pytest.PytestUnhandledThreadExceptionWarning` 全量定位。
- R5：`app.openapi()` 实查 **226 paths / 291 ops，重复 operationId = []**；`/library/novel/ocr/tasks` 等新路径无双前缀；`_ensure_profile_router_mounted` 已删。

### 2.7 t27 R7/R8 ✅

- 源码态：`./.venv/Scripts/python.exe run_server.py --check-infra` → `{"ok": true, "infra": "D:\\Project\\infra\\infra-core\\src\\infra\\__init__.py", "editable": true, "warnings": ["editable=true：… 不能作为发布包证据 …"], modules 5×true}`，stderr 亦有告警行。
- 冻结包：`dist/source-manager-backend/source-manager-backend.exe --check-infra` → `{"ok": true, "infra": "…\\_internal\\infra\\__init__.py", "editable": false, "warnings": [], modules 5×true}` → 两种口径已能区分，R7 达成。
- R8 文档：`docs/product/facts.md:174-177` 证据表 4 行（依赖锁定/安装入口、发布校验真实安装包、`--check-infra` 判定口径、F7 渠道「有条件可用」）；`docs/reviews/2026-12-12-audit/00-总览.md:144` 新增「十、修复状态」；`docs/requirements/by-area/release-and-quality.md:25/26/31` 已更新为 885 passed、CI 分片、E2E 现状。

### 2.8 api-schema.d.ts 串味检查 ✅

`gen-api-types --check` → `[openapi] OK（17510 行）`。相对 HEAD 的新增路径**只有 4 条**，逐一对应批 2 预期：

```
/library/novel/ocr/tasks/{task_id}
/library/novel/ocr/tasks/{task_id}/retry
/library/collections/{collection_id}/export/progress
/library/collections/{collection_id}/export/cancel
```

无其他成员半成品的意外契约；`paths 222→226 / ops 287→291`，增量与 4 条新端点严格相符。

## 3. 需要返工 / 建议跟进的残留

| # | 级别 | 内容 | 建议 |
|---|---|---|---|
| 1 | **中** | F11 只修了 16/28，剩 13 个缺最左索引，含 04-H4 的实测表 `ai_index_version_attributes`；删除单资源在该表 100 万行时仍是 174–303ms 量级 | 新增 `0080_fk_leftmost_indexes_2.sql` 补齐 13 条（`ai_index_version_*`、`ai_vectors/ai_hashes/ai_documents`、`playback_progress.file_id`、`novel/comic_progress`、`resource_tags.tag_id`、`person_profiles.person_id`、`novel_rule_hits.rule_id`、`ai_subtitle_sources.track_id`）；`resource_tags` 需 `(tag_id, resource_id)` 复合或单列，按查询取向定 |
| 2 | **中（测试口径）** | `test_fk_indexes.py` docstring 称「所有外键子列都能走索引」，实际只断言自建 16 条列表 | 改为全量枚举断言（foreign_key_list × index_list），让漏项直接红 |
| 3 | 低 | R4 全量仍有 `Event loop is closed` 线程警告（17 warnings） | `-W error::pytest.PytestUnhandledThreadExceptionWarning` 全量定位来源，逐个 dispose |
| 4 | 低 | `main.ts:14/45` 注册未使用 `vue-video-player`（含 `video.js` css），入口死重 ≈1.76MB | 删除注册与 import，重新 build 核对入口体积（t25 实测去掉后 1,201.49 kB） |
| 5 | 低 | 导出 409（`export_running`/`export_not_running`）缺端点级用例 | 补 2 条 API 测试 |
| 6 | 低（UX） | runCommand 拒绝含空格路径只报「不在允许列表」 | 文案补「含空格的路径请改用系统默认」 |
| 7 | 低 | F8 部分页失败结果仅进程内存（`_partial` ≤16），重启后前端只见 `interrupted` | 自述未提；建议在横幅文案里区分「本次会话部分失败」与「任务中断」 |

## 4. 未覆盖 / 存疑

- 未起常驻服务、未跑 Electron 真机、未跑 e2e（nightly 范围）；未重打安装包，故「发布包是否含 infra」仍以冻结后端 `--check-infra` 为间接证据（R7 已把口径区分清楚）。
- F14 的「连接断开时清理」只在单测层验证（取消路径），未做真实 HTTP 断开集成测试。
- 未对 26 条迁移做旧库升级演练（批 2 只新增 2 个脚本，风险低）。
- `comparison` 对比度只覆盖设计令牌，未扫全仓硬编码颜色（交给 design-tokens 门禁，已知不查对比度）。

## 5. 结论

批 2 的 7 项修复：**6 PASS / 1 PARTIAL（F11）**，另有 1 项（R4）在 PASS 内记部分残留。全量回归四条命令全绿（后端 935 passed，前端 typecheck/lint/test/build 全 0，OpenAPI 契约一致），无阻塞问题、无契约串味，可以进入提交；**建议把 F11 的剩余 13 条索引与测试口径改写作为紧随其后的一小批**（工作量 S，纯 SQL + 1 个测试改写）——否则「库越大越难用」的主因之一在文档里会被误记为已解决。
