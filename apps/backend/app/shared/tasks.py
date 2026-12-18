"""统一任务表：状态落库，重启后仍能显示"被中断"。

三种任务原先各有一套内存状态（刮削队列、导入 job、AI job），共同的问题是
进程一重启就什么都不知道了。这里只做一件事：把任务的生命周期写进 SQLite。
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.log import logger

KIND_SCRAPE = "scrape"
KIND_IMPORT = "import"
KIND_AI_INDEX = "ai_index"
KIND_OCR_TEXT = "ocr_text"

QUEUED = "queued"
RUNNING = "running"
DONE = "done"
FAILED = "failed"
CANCELLED = "cancelled"
INTERRUPTED = "interrupted"
SUPERSEDED = "superseded"

ACTIVE_STATES = (QUEUED, RUNNING)
RETENTION_DAYS = 7
# 进程重启时统一给「上次没跑完」的任务写一句人话，否则前端只能显示 interrupted
INTERRUPTED_REASON = "进程重启，任务被中断"
# 同一 dedupe_key 只能有一个活动行；原批次里多出来的那几条会走到这里
SUPERSEDED_REASON = "同一任务重复排队，已取消"
# 「可重试」判据的唯一来源：requeue / tasks_api._to_out / ocr_jobs.job_state 都从这里取，
# 免得三个入口各写一套把「已有重试按钮但接口回 409」这类矛盾再放出来。
RETRYABLE_STATES = (FAILED, INTERRUPTED, CANCELLED)


def is_retryable(state: str | None, error: str | None, *, kind: str | None = None) -> bool:
    """失败类终态可重试；OCR 行 done 但带 error 也属「结果不完整」，同样可重试。"""
    if state in RETRYABLE_STATES:
        return True
    return state == DONE and kind == KIND_OCR_TEXT and bool(error)


def retryable_sql(alias: str = "") -> str:
    """`is_retryable` 的 SQL 形态；绑定参数 :failed/:interrupted/:cancelled/:done/:ocr_kind。"""
    col = f"{alias}." if alias else ""
    return (
        f"({col}state IN (:failed, :interrupted, :cancelled)"
        f" OR ({col}state = :done AND {col}kind = :ocr_kind AND {col}error IS NOT NULL))"
    )


def _retryable_params() -> dict[str, str]:
    return {
        "failed": FAILED,
        "interrupted": INTERRUPTED,
        "cancelled": CANCELLED,
        "done": DONE,
        "ocr_kind": KIND_OCR_TEXT,
    }



def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


async def create(
    session: AsyncSession,
    *,
    kind: str,
    title: str,
    resource_id: int | None = None,
    dedupe_key: str | None = None,
    total: int = 0,
    payload: dict[str, Any] | None = None,
) -> str | None:
    """建任务；同 kind + dedupe_key 已有活动任务时返回 None（防重复）。"""
    task_id = uuid.uuid4().hex
    try:
        await session.execute(
            text(
                "INSERT INTO tasks (id, kind, resource_id, dedupe_key, title, state, total, payload, created_at)"
                " VALUES (:id, :kind, :rid, :key, :title, :state, :total, :payload, :now)"
            ),
            {
                "id": task_id,
                "kind": kind,
                "rid": resource_id,
                "key": dedupe_key,
                "title": title,
                "state": QUEUED,
                "total": total,
                "payload": json.dumps(payload, ensure_ascii=False) if payload else None,
                "now": _now(),
            },
        )
        await session.commit()
        return task_id
    except Exception:  # noqa: BLE001 - 唯一索引冲突即视为重复
        await session.rollback()
        return None


async def requeue_import(session: AsyncSession, task_id: str) -> bool:
    result = await session.execute(text(f'''
        UPDATE tasks SET state = :queued, done = 0, total = 0, percent = 0, error = NULL,
                         finished_at = NULL, started_at = NULL
        WHERE id = :id AND kind = :kind AND {retryable_sql()}
          AND NOT EXISTS (SELECT 1 FROM tasks active WHERE active.kind = tasks.kind
                          AND active.dedupe_key = tasks.dedupe_key AND active.state IN (:queued, :running))
    '''), {'id': task_id, 'kind': KIND_IMPORT, 'queued': QUEUED, 'running': RUNNING,
           **_retryable_params()})
    await session.commit()
    return result.rowcount == 1


async def requeue(session: AsyncSession, task_id: str, kind: str) -> bool:
    """把可重试的任务放回队列（同 kind 且有活动任务时不动）。

    可重试 = 失败/中断/取消，或 OCR 行 done 但带 error（部分页失败，结果不完整）。
    """
    result = await session.execute(text(f'''
        UPDATE tasks SET state = :queued, done = 0, total = 0, percent = 0, error = NULL,
                         finished_at = NULL, started_at = NULL
        WHERE id = :id AND kind = :kind AND {retryable_sql()}
          AND NOT EXISTS (SELECT 1 FROM tasks active WHERE active.kind = tasks.kind
                          AND active.dedupe_key = tasks.dedupe_key AND active.state IN (:queued, :running))
    '''), {'id': task_id, 'kind': kind, 'queued': QUEUED, 'running': RUNNING,
           **_retryable_params()})
    await session.commit()
    return result.rowcount == 1


async def start(session: AsyncSession, task_id: str) -> None:
    await session.execute(
        text(
            "UPDATE tasks SET state = :state, started_at = :now, heartbeat_at = :now,"
            " attempts = attempts + 1 WHERE id = :id"
        ),
        {"state": RUNNING, "now": _now(), "id": task_id},
    )
    await session.commit()


async def progress(
    session: AsyncSession,
    task_id: str,
    *,
    done: int | None = None,
    total: int | None = None,
    percent: float | None = None,
) -> None:
    await session.execute(
        text(
            "UPDATE tasks SET"
            " done = COALESCE(:done, done),"
            " total = COALESCE(:total, total),"
            " percent = COALESCE(:percent, percent),"
            " heartbeat_at = :now"
            " WHERE id = :id"
        ),
        {"done": done, "total": total, "percent": percent, "now": _now(), "id": task_id},
    )
    await session.commit()


async def _set_terminal(
    session: AsyncSession,
    task_id: str,
    target: str,
    assignments: str,
    params: dict[str, Any],
) -> None:
    """仅允许 queued/running → 终态；晚到的终态写入不得覆盖已有结果。"""
    result = await session.execute(
        text(
            f"UPDATE tasks SET {assignments}"
            " WHERE id = :id AND state IN (:queued, :running)"
        ),
        {**params, "id": task_id, "queued": QUEUED, "running": RUNNING},
    )
    if result.rowcount != 1:
        await session.rollback()
        logger.warning(
            "忽略任务终态写入（任务不存在或已结束）id=%s -> %s", task_id, target
        )
        return
    await session.commit()


async def finish(session: AsyncSession, task_id: str) -> None:
    await _set_terminal(
        session,
        task_id,
        DONE,
        "state = :state, percent = 100, finished_at = :now, heartbeat_at = :now",
        {"state": DONE, "now": _now()},
    )


async def fail(session: AsyncSession, task_id: str, reason: str) -> None:
    await _set_terminal(
        session,
        task_id,
        FAILED,
        "state = :state, error = :error, finished_at = :now, heartbeat_at = :now",
        {"state": FAILED, "error": reason[:300], "now": _now()},
    )


async def note_error(session: AsyncSession, task_id: str, reason: str) -> None:
    """只写失败原因、不改状态：用于「做完了但有问题」（部分页失败）这类非终态信息。

    前端轮询 `GET /tasks/{id}` 时读到的 error 就是这条；重启后依然在表里。
    """
    await session.execute(
        text("UPDATE tasks SET error = :error WHERE id = :id"),
        {"error": reason[:300], "id": task_id},
    )
    await session.commit()


async def cancel(session: AsyncSession, task_id: str) -> None:
    await _set_terminal(
        session,
        task_id,
        CANCELLED,
        "state = :state, finished_at = :now",
        {"state": CANCELLED, "now": _now()},
    )


async def list_tasks(session: AsyncSession, *, states: tuple[str, ...] | None = None) -> list[dict]:
    sql = "SELECT * FROM tasks"
    params: dict[str, Any] = {}
    if states:
        placeholders = ", ".join(f":s{i}" for i in range(len(states)))
        sql += f" WHERE state IN ({placeholders})"
        params = {f"s{i}": state for i, state in enumerate(states)}
    sql += " ORDER BY created_at DESC LIMIT 200"
    rows = (await session.execute(text(sql), params)).mappings().all()
    return [dict(row) for row in rows]


async def recover_on_startup(session: AsyncSession) -> dict[str, int]:
    """上次进程留下的 running：一律标成 interrupted，绝不静默续跑。

    自动重排时**每个 dedupe_key 只放回一个**——唯一索引要求同类任务只能有一个
    活动行，一次放回多条会直接抛 IntegrityError 把启动搞崩（已踩过）。
    同一批次里的其余任务标记为 cancelled，避免它们永远停在 interrupted。
    """
    interrupted = 0
    requeued = 0
    superseded = 0
    try:
        result = await session.execute(
            text(
                "UPDATE tasks SET state = :interrupted,"
                " error = COALESCE(error, :reason), heartbeat_at = :now"
                " WHERE state = :running OR (state = :queued AND kind = :import_kind)"
            ),
            {"interrupted": INTERRUPTED, "running": RUNNING, "queued": QUEUED,
             "import_kind": KIND_IMPORT, "reason": INTERRUPTED_REASON, "now": _now()},
        )
        await session.commit()
        interrupted = result.rowcount or 0

        # 历史遗留的 cover 任务没有生产者/消费者（审查 02-M7）：不再入队，直接落
        # cancelled，免得任务中心永久显示排队中/已中断且重试 409。
        await session.execute(
            text(
                "UPDATE tasks SET state = :cancelled,"
                " finished_at = COALESCE(finished_at, :now),"
                " error = COALESCE(error, :reason)"
                " WHERE kind = 'cover'"
                " AND state IN (:queued, :running, :interrupted)"
            ),
            {"cancelled": CANCELLED, "now": _now(),
             "reason": "该任务类型已停用，已取消",
             "queued": QUEUED, "running": RUNNING, "interrupted": INTERRUPTED},
        )

        for kind in (KIND_SCRAPE,):
            rows = (
                await session.execute(
                    text(
                        "SELECT id, dedupe_key FROM tasks"
                        " WHERE kind = :kind AND state = :interrupted"
                        " ORDER BY created_at DESC"
                    ),
                    {"kind": kind, "interrupted": INTERRUPTED},
                )
            ).mappings().all()
            seen: set[str] = set()
            for row in rows:
                key = row["dedupe_key"] or row["id"]
                if key in seen:
                    await session.execute(
                        text(
                            "UPDATE tasks SET state = :cancelled,"
                            " error = COALESCE(error, :reason) WHERE id = :id"
                        ),
                        {"cancelled": CANCELLED, "reason": SUPERSEDED_REASON, "id": row["id"]},
                    )
                    superseded += 1
                    continue
                seen.add(key)
                await session.execute(
                    text("UPDATE tasks SET state = :queued WHERE id = :id"),
                    {"queued": QUEUED, "id": row["id"]},
                )
                requeued += 1
        await session.commit()
    except Exception:  # noqa: BLE001 - 恢复失败绝不能挡住启动
        await session.rollback()
    return {"interrupted": interrupted, "requeued": requeued, "superseded": superseded}

async def prune(session: AsyncSession, days: int = RETENTION_DAYS) -> int:
    """清理过期终态任务，避免表无限增长。"""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    result = await session.execute(
        text(
            "DELETE FROM tasks WHERE state IN (:done, :failed, :cancelled, :superseded)"
            " AND COALESCE(finished_at, created_at) < :cutoff"
        ),
        {"done": DONE, "failed": FAILED, "cancelled": CANCELLED,
         "superseded": SUPERSEDED, "cutoff": cutoff},
    )
    await session.commit()
    return result.rowcount or 0
