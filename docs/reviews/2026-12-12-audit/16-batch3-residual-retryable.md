# 批 3 残留修复（t42）：done+error 重试闭环 + retryable 判据统一

日期：2026-12-12　任务：t42（承接 t39 PARTIAL，verifier t41 判定 Medium）
状态：**已修复**，未提交（工作树）

## 1. 问题复述

t39 让「部分页识别失败」的 OCR 任务变成 `state=done` + `error` 非空，目的是重启后仍能看出结果不完整。但三处「可重试」判断各写一套：

| 位置 | t39 判据 | 后果 |
| --- | --- | --- |
| `ocr_jobs.job_state` | `state∈{failed,interrupted,cancelled} or bool(error)` | 前端 NovelReader 显示「重试」按钮 |
| `tasks_api._to_out`（`/tasks` 列表） | `state∈{failed,interrupted,cancelled}` | 任务中心 DONE → `retryable=False`，与上一条**相反** |
| `tasks.requeue` 的 WHERE | `state IN (failed,cancelled,interrupted)` | `POST /tasks/{id}/retry` 命中不了 done 行 → **必回 409** |

即：界面给了重试入口，点下去一定失败。旧用例 `test_done_task_with_partial_failure_is_retryable` 只断言了 `state`/`error`，没有走闭环，所以没抓到。

## 2. 修复

### 2.1 判据唯一来源 `app/shared/tasks.py`

```python
RETRYABLE_STATES = (FAILED, INTERRUPTED, CANCELLED)

def is_retryable(state, error, *, kind=None) -> bool:
    """失败类终态可重试；OCR 行 done 但带 error 也属「结果不完整」，同样可重试。"""
    if state in RETRYABLE_STATES:
        return True
    return state == DONE and kind == KIND_OCR_TEXT and bool(error)

def retryable_sql(alias="") -> str:
    """is_retryable 的 SQL 形态；绑定参数 :failed/:interrupted/:cancelled/:done/:ocr_kind。"""
    col = f"{alias}." if alias else ""
    return (
        f"({col}state IN (:failed, :interrupted, :cancelled)"
        f" OR ({col}state = :done AND {col}kind = :ocr_kind AND {col}error IS NOT NULL))"
    )
```

`is_retryable` 与 `retryable_sql` 是同一条规则的 Python / SQL 两种形态，参数由 `_retryable_params()` 一处给出。

### 2.2 三处调用点

- `tasks.requeue` / `tasks.requeue_import`：WHERE 由 `state IN (...)` 换成 `{retryable_sql()}`。`kind = :kind` 仍在 WHERE 里，OCR 的 done+error 行因此可被重置为 `queued`，并清 `error/done/total/percent/finished_at/started_at`（与 failed 重试同一条 UPDATE 路径）。`retryable_sql` 里带 `kind = :ocr_kind`，所以**非 OCR 的 done 行不会因为新判据被误requeue**。
- `tasks_api._to_out`：`retryable` 的 OCR 分支改为 `tasks.is_retryable(row["state"], row.get("error"), kind=row["kind"])`；删除本地常量 `_OCR_RETRY_STATES`。
- `tasks_api.retry_task`：OCR 分支的前置判断同样换成该函数（保留 `kind == KIND_OCR_TEXT` 短路，import / scrape 分支顺序不变）。
- `ocr_jobs.job_state`：`retryable = tasks.is_retryable(state, row['error'], kind=KIND_OCR_TEXT)`。内存里有 `_partial` 且 `failed_pages` 非空时仍按 `bool(failed_pages)` 置 True（同一语义的「内存态」版本）。

## 3. 测试

新增/改动（均在 `apps/backend/tests/`）：

| 文件 | 用例 | 断言 |
| --- | --- | --- |
| `test_collection_export_api.py` | `test_done_task_with_partial_failure_is_retryable`（加强） | `/tasks` 列表项 `retryable=True`（原来只断言 state/error） |
| 同上 | `test_done_with_error_retry_closes_loop`（新） | `POST /tasks/{id}/retry` → 200；响应 `state=queued, error=None, done=0, retryable=False`；DB 行同样重置（`done=0, percent=0, error=NULL`） |
| 同上 | `test_non_ocr_done_with_error_stays_unretryable`（新） | 非 OCR 的 done+error：列表 `retryable=False`，重试仍回 409（不波及其它 kind） |
| `test_ocr_job_persistence.py` | `test_partial_failure_done_row_can_be_requeued`（新） | 部分页失败 + 模拟重启后 `retry_job` 不再返回 None，行回到 `queued` 且 `(state,error,done,total,percent)=(queued,None,0,0,0)` |
| 同上 | `test_retryable_predicate_matches_requeue_for_every_state`（新，5 subtests） | failed / interrupted / cancelled / done(无 error) / done(有 error) 五种状态下，`is_retryable` 与 `requeue` 返回值逐一相等（True/True/True/False/True） |

「重启」仍沿用 t39 的模拟方式：`ocr_jobs.reset_for_tests()` 清内存 + 新会话读同一库。

## 4. 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `.venv/Scripts/python.exe -m pytest tests/test_ocr_job_persistence.py -q` | 0 | 8 passed, 5 subtests passed |
| `.venv/Scripts/python.exe -m pytest tests/test_collection_export_api.py -q` | 0 | 9 passed |
| `.venv/Scripts/python.exe -m pytest tests/test_tasks.py tests/test_ocr_jobs.py tests/test_collection_export.py tests/test_api_envelope.py tests/test_ocr_job_persistence.py tests/test_collection_export_api.py tests/test_novel_ocr.py -q` | 0 | 69 passed, 5 subtests passed |
| `.venv/Scripts/python.exe -m pytest tests -q`（全量） | 0 | 见 §5 |
| `pnpm --filter desktop openapi:check` | 0 | 见 §5 |

## 5. 验证结果

- 全量后端：**958 passed, 1 skipped, 0 failed**（t39 基线 954，本任务净增 4 个 test 函数：2 个 API 级 + 2 个 DB 级）。
- `openapi:check`：**OK，类型声明未漂移**（17510 行；本次只改 WHERE/判据，没有增删路由或 schema 字段，故未跑 `gen-api-types`）。
- `check:file-size`：**OK**（7 个文件超软目标但未超基线）。
- 未 commit。

## 6. 残留

1. `job_state` 在「内存里还有 `_partial`」时用 `bool(failed_pages)` 单独判定，与 `is_retryable` 不是同一行代码。语义一致（部分页失败即结果不完整），但严格说这仍是第二处写法；若要彻底单一来源，可让 `_partial` 场景也走 `is_retryable(state, error)`，但那样「内存里有残缺结果、DB 又还没来得及写 error」时窗口期内会判 False，当前写法反而更保守正确。
2. `POST /tasks/{id}/retry` 对 OCR 依赖 `ocr_jobs.retry_job` 里的 `_spawn`；端点级用例把 `_spawn` patch 成 no-op 以断言「排队态」契约，真实执行路径由 `tests/test_ocr_jobs.py` 覆盖。
3. 未提交，未改前端；`/tasks` 之外的其它 retryable 语义（scrape、import）保持原样，未纳入统一判据。
