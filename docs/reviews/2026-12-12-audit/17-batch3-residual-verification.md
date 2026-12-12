# 批 3 残留修复聚焦复验：t42（OCR done+error 重试闭环）+ t43（命令模板字面引号剥离）

- 复核人：verifier（独立复验员，不采信成员自述，全部结论由本人命令产出）
- 时间：2026-12-12 20:03–20:25
- 对象：工作树未提交改动（HEAD `5d00370`，无新 commit）
- 手法：读 diff 定契约 → 自写探针（TestClient + 临时 SQLite / node 直引 TS 源）→ 定向用例 → 全量门禁
- 约束遵守：只读源码，未改源码/测试/配置，未 commit / 未 stash

## 0. 结论速览

| 项 | 判定 | 一句话 |
|---|---|---|
| t42 | **PASS** | 判据收敛到 `tasks.is_retryable` 单一来源；自造 done+error 的 OCR 任务，`job_state`／`GET /tasks`／`POST retry` 三处一致，重试 200 入队且 error 清空，非 OCR 的 done 仍 409 未被误放宽 |
| t43 | **PASS** | `mpv --play "{path}"` 替换后 argv 为 `["--play","C:\media\a b.mkv"]`，无字面引号；未闭合引号、空格路径、`mpv.bat`/`cmd` 白名单、粘后缀占位符行为全部符合契约 |
| 全量回归 | **PASS** | 后端 958 passed + 1 skipped + 30 subtests（664.94s）；`check:desktop` 113 tests；`preflight:ci` 通过；入口 chunk 1,204.98 kB 未变大 |
| 工作树 | **PASS** | 无 commit、无新 stash；80 项变动（59 M / 18 ?? / 3 D），新增 3 个未跟踪均为报告 |

无 FAIL、无 PARTIAL。两条残留修复均可合入。

## 1. t42 — OCR done+error 重试闭环（PASS）

### 1.1 判据是否真的只有一处

diff 后代码收敛情况（逐一读过，非仅看描述）：

| 位置 | 实现 |
|---|---|
| `apps/backend/app/shared/tasks.py:39` | `RETRYABLE_STATES = (FAILED, INTERRUPTED, CANCELLED)` |
| `apps/backend/app/shared/tasks.py:42` | `is_retryable(state, error, *, kind)`：失败类终态，或 `state==DONE 且 kind==KIND_OCR_TEXT 且 bool(error)` |
| `apps/backend/app/shared/tasks.py:49` | `retryable_sql(alias="")`：`(state IN (:failed,:interrupted,:cancelled) OR (state=:done AND kind=:ocr_kind AND error IS NOT NULL))` |
| `apps/backend/app/shared/tasks.py:58` | `_retryable_params()` 绑 5 个参数 |
| `apps/backend/app/shared/tasks.py:110 / :123` | `requeue_import` 与 `requeue` 的 WHERE 都换成 `{retryable_sql()}`，重置 state=queued 并清 error/done/total/percent/finished_at/started_at |
| `apps/backend/app/tasks_api/router.py:156` | `retry_task`：import→`_resumable_import`、scrape→`retry_failed_task`、OCR→`tasks.is_retryable(...)`；其余 409 |
| `apps/backend/app/tasks_api/router.py` `_to_out` | 已删本地 `_OCR_RETRY_STATES`，改调 `tasks.is_retryable` |
| `apps/backend/app/library/application/ocr_jobs.py` `job_state` | `retryable = tasks.is_retryable(state, row['error'], kind=KIND_OCR_TEXT)` |

结论：写侧（requeue SQL）与读侧（HTTP 序列化、job_state）同源，成员所述"三处各写一套"的问题已消除。

### 1.2 独立探针（30/30 checks passed）

探针：`C:/Users/cwt/AppData/Local/Temp/t42_probe.py`，TestClient + 临时目录 SQLite + `db.migrate`，数据自造（不读生产库），`_spawn` patch 为 no-op 以断言排队态契约。

| # | 断言 | 实测 |
|---|---|---|
| 1 | done+error 的 OCR 行，`tasks.is_retryable` | `True` |
| 2 | 同一行 `ocr_jobs.job_state(...)['retryable']`（真跑 async session） | `True` |
| 3 | `GET /tasks` 列表项 `retryable` | `True` |
| 4 | `POST /tasks/{id}/retry` | **200**，响应 `state='queued'`、`error=None` |
| 5 | DB 同行字段重置 | `('queued', None, 0, 0, 0.0, None, None)` — state/error/done/total/percent/started_at/finished_at 全清 |
| 6 | 重试后该项 `retryable` / `state` | `False` / `queued`（一致性收敛） |
| 7 | 八种状态判据 vs DB 读值逐一相等 | failed / interrupted / cancelled = True；done(无 error) = False；done+error = True；running / queued / superseded = False |
| 8 | 非 OCR 的 `done+error`（scrape）：`is_retryable` / 列表 / `POST retry` | `False` / `False` / **409**，且 DB 行仍 `('done','scrape err')` 未被误清 |
| 9 | 非 OCR 的 `failed` 仍 `retryable=True` | True（没误伤） |

即："有重试按钮却回 409"的闭环已打通，且 done 分支的 `kind = :ocr_kind` 守卫确实没把 scrape/import 的 done 行拉进 requeue。

### 1.3 残留（非缺陷，沿用成员声明并已复核）

`ocr_jobs.job_state` 在 `state==DONE` **且进程内存里还有 `_partial`** 时，仍用 `out['retryable'] = bool(partial.get('failed_pages'))` 覆盖。读代码确认这是有意保守：那个窗口期 DB 的 error 还没落库，用内存里的 failed_pages 判定比 `is_retryable` 更准确；两处结论在"结果不完整"语义上一致。建议后续（S）把"结果完整性"也建模进 `is_retryable`，但当前不构成缺陷。

## 2. t43 — 命令模板占位符字面引号剥离（PASS）

探针：`C:/Users/cwt/AppData/Local/Temp/t43_probe.mjs`，`node --experimental-strip-types` 直引 `apps/desktop/src/main/infrastructure/commandAllowlist.ts`，替换按 `shellOpen.ts:216` 的 `token.split('{path}').join(target)` 复刻。**14/14 checks passed**：

| 输入 | 期望 | 实测 |
|---|---|---|
| `mpv --play "{path}"` | 去引号、单 argv | `["--play","C:\media\a b.mkv"]`，无字面引号 ✅ |
| `mpv --play "{path}` | quoteUnclosed | `quoteUnclosed` ✅ |
| `C:\Program Files\mpv\mpv.exe --play {path}`（exe 未引号） | pathHasSpaces | `pathHasSpaces` ✅ |
| `mpv.bat {path}` / `cmd /c {path}` | notAllowed | `notAllowed` / `notAllowed` ✅ |
| `mpv --play {path}` | 正常 | `["--play","C:\media\a b.mkv"]` ✅ |
| `--sub-file={path}` 形态 | 放行 | `["--sub-file=C:\media\a b.mkv"]` ✅ |
| `"C:\Program Files\mpv\mpv.exe" --play "{path}"` | 正常 | `["--play","C:\media\a b.mkv"]` ✅ |
| `mpv {path}x` | badArgument | `badArgument` ✅ |
| `mpv "" {path}` | badArgument | `badArgument` ✅ |
| `mpv "x{path}` | quoteUnclosed | `quoteUnclosed` ✅ |
| `"C:\Program Files\mpv\mpv.exe" {path}` | exe 带空格可解析 | `C:\Program Files\mpv\mpv.exe` ✅ |

实现核对：`commandAllowlist.ts:123 PLACEHOLDER_TOKEN = /^(?:--?[\w.-]+=)?\{path\}$/`、`:218 splitArgs()`（引号感知切词、剥外层引号、未闭合/半包/空引号报错）；白名单与路径校验逻辑未被放宽（`notAllowed` 分支先于占位符处理）。

## 3. 全量门禁（PASS）

| 命令 | 退出码 | 数字 |
|---|---|---|
| `python -m pytest -q apps/backend/tests` | **0** | **958 passed, 1 skipped, 30 subtests**, 664.94s（0:11:04） |
| `pnpm check:desktop` | **0** | 56.59s；file-size OK / design-tokens OK（57 文件）/ encoding OK / import-boundaries OK（41 文件 87 条在基线内）/ sfc-blocks OK / i18n-usage OK / lint 0 / **test 113 passed 0 failed** / openapi:check「17510 行一致」 |
| `pnpm --filter desktop build` | **0** | 2.07s；`index-DYz9Mun7.js` = **1,204.98 kB**（与 t41 一致，未变大）；`index-C37bLORp.css` = 85.01 kB |
| `pnpm preflight:ci` | **0** | 46.46s，「CI 预检通过」 |

交叉核对：后端 954→958（+4，与 t42 声明的 4 个 test 函数吻合）；桌面 107→113（+6，与 t43 声明的 6 例吻合）。

## 4. 工作树核查

- HEAD 仍 `5d00370`，**无新 commit**；`git stash list` 3 条均为 **2026-09-12** 的旧 WIP（feat-infopanel / change/align-resource-api / feat-tags），非本批产物，**无新增 stash**。
- `git status --porcelain` 80 项 = 59 M / 18 ?? / 3 D。相对 t41 快照（77 = 59/15/3）新增 3 个未跟踪文件全部是报告：`14-batch3-verification.md`、`16-batch3-residual-quoting.md`、`16-batch3-residual-retryable.md`。
- 3 个删除仍是 t37 的分层迁移（`domain/prompts/settings.ts`、`infrastructure/consume/consumeResource.ts`、`players.ts`），与 t37 报告一致。
- 无与本批无关的意外改动。

## 5. 未覆盖

1. **真实页级执行**：t42 探针把 `_spawn` patch 成 no-op 以断言"排队态"契约，真实执行路径由 `tests/test_ocr_jobs.py` 覆盖（6 例）；未跑真实 OCR 引擎与真实 Electron 渲染进程。
2. **命令真执行**：t43 只验证"解析 → argv"，未真启动外部播放器；本轮不启动常驻服务。
3. **打包产物**：未重复验证 NSIS 安装包、签名、updater 通道（属 09/10 报告范围，未变化）。
4. 后端 pytest 有 `PytestUnhandledThreadExceptionWarning` 等 17 条 warning、1 skipped，与改动前同源（t41 亦为 1 skipped），未逐条归因。

## 6. 结论

t42、t43 均 **PASS**，可在当前工作树上直接合入；全量门禁与工作树状态无回归，入口 chunk 尺寸未受影响。唯一建议是后续（S）把"结果完整性"并入 `is_retryable` 以彻底消除 `job_state` 的第二处判定写法。
