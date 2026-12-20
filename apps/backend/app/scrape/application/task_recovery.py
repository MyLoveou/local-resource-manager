"""Bind task-center rows to the scraper execution that owns them."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.scrape.domain.models import ScrapeJob, ScrapeJobStatus
from app.scrape.infrastructure.repo import ScrapeRepository
from app.shared import tasks

_KEY_PREFIX = "scrape-job:"


def scrape_job_id(key: str | None) -> int | None:
    if not key or not key.startswith(_KEY_PREFIX):
        return None
    suffix = key.removeprefix(_KEY_PREFIX)
    return int(suffix) if suffix.isascii() and suffix.isdigit() and len(suffix) <= 18 else None


def _key(job_id: int) -> str:
    return f"{_KEY_PREFIX}{job_id}"


async def _active_task(session: AsyncSession, job_id: int) -> str | None:
    return await session.scalar(text(
        "SELECT id FROM tasks WHERE kind = :kind AND dedupe_key = :key "
        "AND state IN ('queued', 'running')"
    ), {"kind": tasks.KIND_SCRAPE, "key": _key(job_id)})


async def claim_task(session: AsyncSession, job: ScrapeJob) -> str | None:
    assert job.id is not None
    task_id = await _active_task(session, job.id)
    if task_id is None:
        task_id = await tasks.create(
            session, kind=tasks.KIND_SCRAPE, resource_id=job.resource_id,
            title=f"刮削 · {job.query}" if job.query else "刮削", dedupe_key=_key(job.id),
        )
    if task_id is not None:
        await tasks.start(session, task_id)
    return task_id


async def reconcile_tasks(session: AsyncSession) -> None:
    rows = (await session.execute(text(
        "SELECT id, dedupe_key, resource_id FROM tasks "
        "WHERE kind = :kind AND state IN ('queued', 'running') ORDER BY created_at DESC, id"
    ), {"kind": tasks.KIND_SCRAPE})).mappings().all()
    repo = ScrapeRepository(session)
    for row in rows:
        task_id = row["id"]
        job_id = scrape_job_id(row["dedupe_key"])
        if job_id is None:
            job_id = await session.scalar(text("""
                SELECT id FROM scrape_jobs WHERE resource_id = :resource_id
                  AND ('scrape:' || resource_id || ':' || COALESCE(query, 'None')) = :legacy_key
                ORDER BY started_at IS NULL, started_at DESC, id DESC LIMIT 1
            """), {"resource_id": row["resource_id"], "legacy_key": row["dedupe_key"]})
        job = await repo.get_job(job_id) if job_id is not None else None
        if job is None:
            await tasks.fail(session, task_id, "找不到原刮削任务，请从资源重新发起")
        elif job.status == ScrapeJobStatus.DONE:
            await tasks.finish(session, task_id)
        elif job.status == ScrapeJobStatus.FAILED:
            await tasks.fail(session, task_id, job.error or "刮削失败")
        elif (existing := await _active_task(session, job_id)) not in (None, task_id):
            await tasks.cancel(session, task_id)
        else:
            await session.execute(
                text("UPDATE tasks SET dedupe_key = :key WHERE id = :id"),
                {"key": _key(job_id), "id": task_id},
            )
            await session.commit()


async def retry_failed_task(session: AsyncSession, job_id: int, task_id: str) -> bool:
    result = await session.execute(text("""
        UPDATE scrape_jobs SET status = 'queued', error = NULL, started_at = NULL,
                              finished_at = NULL, match_count = 0
        WHERE id = :job AND status = 'failed'
    """), {"job": job_id})
    if not result.rowcount:
        await session.rollback()
        return False
    result = await session.execute(text("""
        UPDATE tasks SET state = 'queued', error = NULL, finished_at = NULL, percent = 0
        WHERE id = :id AND kind = :kind AND dedupe_key = :key AND state = 'failed'
          AND NOT EXISTS (
            SELECT 1 FROM tasks active WHERE active.kind = :kind AND active.dedupe_key = :key
              AND active.state IN ('queued', 'running')
          )
    """), {"id": task_id, "kind": tasks.KIND_SCRAPE, "key": _key(job_id)})
    if not result.rowcount:
        await session.rollback()
        return False
    await session.commit()
    return True
