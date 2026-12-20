"""任务中心 API：读状态、取消、重试。"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared import tasks
from app.library.infrastructure.import_job_store import job_store
from app.library.application.schemas import ImportCreate
from app.library.domain.type_profile import ingest_kind
from app.scrape.application.queue import enqueue_job
from app.scrape.application.task_recovery import retry_failed_task, scrape_job_id
from app.settings.application.relocate import relocation_status
from app.shared.db.db import get_session
from app.shared.models import ApiModel
from app.tasks_api.ai_activity import ai_activity

router = APIRouter(prefix="/tasks", tags=["tasks"])

# OCR 任务可以从任务中心重试：payload 里已经存了文件路径与参数，重排即可。


class TaskOut(ApiModel):
    id: str
    kind: str
    resource_id: int | None = None
    title: str
    state: str
    done: int = 0
    total: int = 0
    percent: float | None = None
    unit: str | None = None
    phase: str | None = None
    message: str | None = None
    failed: int = 0
    cancelable: bool = False
    cancel_requested: bool = False
    retryable: bool = False
    attempts: int = 0
    error: str | None = None
    created_at: str | None = None
    started_at: str | None = None
    finished_at: str | None = None


class TaskListOut(ApiModel):
    items: list[TaskOut] = Field(default_factory=list)


def _resumable_import(row: dict) -> ImportCreate | None:
    if row.get("kind") != tasks.KIND_IMPORT or row["state"] not in {
        tasks.FAILED, tasks.INTERRUPTED, tasks.CANCELLED,
    }:
        return None
    try:
        body = ImportCreate.model_validate(json.loads(row.get("payload") or "{}"))
    except (ValueError, TypeError):
        return None
    return body if body.plan_id is None and ingest_kind(body.type) == "file" else None


def _to_out(row: dict) -> TaskOut:
    job = job_store.active_for_task(row["id"]) if row["kind"] == tasks.KIND_IMPORT else None
    if job is not None:
        row = {
            **row, "done": job.done, "total": job.total,
            "percent": job.percent if job.total or job.percent else None,
            "message": job.message, "unit": "items", "phase": job.phase, "failed": job.skipped_error,
        }
    return TaskOut(
        id=row["id"],
        kind=row["kind"],
        resource_id=row.get("resource_id"),
        title=row["title"],
        state=row["state"],
        done=row["done"] or 0,
        total=row["total"] or 0,
        percent=(
            row.get("percent")
            if row["done"] or row["total"] or row.get("percent") or row.get("unit") else None
        ),
        unit=row.get("unit"),
        phase=row.get("phase"),
        message=row.get("message"),
        failed=row.get("failed", 0),
        cancelable=bool(job and job.cancel_supported and not job.cancel_requested),
        cancel_requested=bool(job and job.cancel_requested),
        retryable=bool(
            (row["kind"] == tasks.KIND_SCRAPE and row["state"] == tasks.FAILED
             and scrape_job_id(row.get("dedupe_key")) is not None)
            or _resumable_import(row) is not None
            or tasks.is_retryable(row["state"], row.get("error"), kind=row["kind"])
        ),
        attempts=row.get("attempts") or 0,
        error=row.get("error"),
        created_at=row.get("created_at"),
        started_at=row.get("started_at"),
        finished_at=row.get("finished_at"),
    )


@router.get("", response_model=TaskListOut)
async def list_tasks(
    state: str | None = None,
    active: bool = False,
    session: AsyncSession = Depends(get_session),
) -> TaskListOut:
    """state=all 看全部；active=1 只看排队与运行中。"""
    states: tuple[str, ...] | None
    if active:
        states = tasks.ACTIVE_STATES
    elif state and state != "all":
        states = (state,)
    else:
        states = None
    rows = await tasks.list_tasks(session, states=states)
    rows.extend(row for row in await ai_activity(session) if states is None or row["state"] in states)
    rows.sort(key=lambda row: (row.get("created_at") or "").replace("T", " "), reverse=True)
    move = relocation_status()
    if move["phase"] in {"preparing", "copying", "rewriting"} and (states is None or tasks.RUNNING in states):
        done, total = int(move["copied_bytes"]), int(move["total_bytes"])
        rows.insert(0, {
            "id": "data-relocation", "kind": "relocate", "title": "迁移数据目录",
            "state": tasks.RUNNING, "phase": move["phase"], "done": done, "total": total,
            "percent": min(100, done * 100 / total) if total else None,
            "unit": "bytes", "message": move["message"],
        })
    return TaskListOut(items=[_to_out(row) for row in rows[:200]])


@router.post("/{task_id}/cancel", response_model=TaskOut)
async def cancel_task(
    task_id: str,
    session: AsyncSession = Depends(get_session),
) -> TaskOut:
    row = (
        await session.execute(text("SELECT * FROM tasks WHERE id = :id"), {"id": task_id})
    ).mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    if row["state"] not in tasks.ACTIVE_STATES:
        raise HTTPException(status_code=409, detail="任务已结束")
    job = job_store.active_for_task(task_id)
    if job is None or not job.cancel_supported:
        raise HTTPException(status_code=409, detail="此任务当前无法安全取消")
    job.cancel_requested = True
    return _to_out(dict(row))


@router.post("/{task_id}/retry", response_model=TaskOut)
async def retry_task(
    task_id: str,
    session: AsyncSession = Depends(get_session),
) -> TaskOut:
    """Hand retry back to the executor that can safely run the work."""
    raw = (await session.execute(
        text("SELECT * FROM tasks WHERE id = :id"), {"id": task_id},
    )).mappings().first()
    if raw is None:
        if await session.scalar(text("SELECT 1 FROM ai_jobs WHERE id = :id"), {"id": task_id}):
            raise HTTPException(status_code=409, detail="请从对应 AI 功能重新运行任务")
        raise HTTPException(status_code=404, detail="任务不存在")
    row = dict(raw)
    if (body := _resumable_import(row)) is not None:
        from app.library.api.imports import submit_import

        await session.rollback()
        await submit_import(body, retry_task_id=task_id)
        return _to_out({**row, "state": tasks.QUEUED, "done": 0, "total": 0, "percent": 0,
                        "started_at": None, "finished_at": None, "error": None})
    if row["kind"] == tasks.KIND_SCRAPE and (job_id := scrape_job_id(row["dedupe_key"])) is not None:
        if await retry_failed_task(session, job_id, task_id):
            await enqueue_job(job_id)
            return _to_out({**row, "state": tasks.QUEUED, "percent": None, "error": None})
    if row["kind"] == tasks.KIND_OCR_TEXT and tasks.is_retryable(
        row["state"], row.get("error"), kind=row["kind"]
    ):
        from app.library.application import ocr_jobs

        if await ocr_jobs.retry_job(session, task_id):
            return _to_out(
                {
                    **row,
                    "state": tasks.QUEUED,
                    "done": 0,
                    "total": 0,
                    "percent": 0,
                    "started_at": None,
                    "finished_at": None,
                    "error": None,
                }
            )
    raise HTTPException(status_code=409, detail="请从对应功能重新运行任务")
