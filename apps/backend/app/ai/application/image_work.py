"""Durable checkpoints for image capability runs."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.application.image_results import ImageCapability
from typing import Literal


async def enqueue(
    session: AsyncSession, job_id: str, capability: ImageCapability | Literal["caption_batch"],
    resource_ids: list[int],
) -> None:
    await session.execute(
        text("INSERT INTO ai_image_work (job_id, resource_id, capability, position) "
             "VALUES (:job, :resource, :capability, :position)"),
        [
            {"job": job_id, "resource": resource_id, "capability": capability, "position": index}
            for index, resource_id in enumerate(dict.fromkeys(resource_ids))
        ],
    )
    await session.commit()


async def pending_items(session: AsyncSession, job_id: str) -> list[int]:
    return list((await session.execute(
        text("SELECT resource_id FROM ai_image_work "
             "WHERE job_id = :job AND state = 'pending' ORDER BY position"),
        {"job": job_id},
    )).scalars())


async def complete(session: AsyncSession, job_id: str, resource_id: int, *, failed: bool) -> None:
    await session.execute(
        text("UPDATE ai_image_work SET state = :state WHERE job_id = :job AND resource_id = :resource"),
        {"job": job_id, "resource": resource_id, "state": "failed" if failed else "done"},
    )
    await session.commit()


async def fail_pending(session: AsyncSession, job_id: str) -> int:
    result = await session.execute(
        text("UPDATE ai_image_work SET state = 'failed' WHERE job_id = :job AND state = 'pending'"),
        {"job": job_id},
    )
    await session.commit()
    return result.rowcount or 0


async def incomplete_runs(session: AsyncSession) -> list[dict]:
    rows = (await session.execute(text(
        "SELECT job_id, capability, count(*) AS total, "
        "sum(state != 'pending') AS done, sum(state = 'failed') AS failed "
        "FROM ai_image_work GROUP BY job_id, capability HAVING sum(state = 'pending') > 0"
    ))).mappings()
    return [dict(row) for row in rows]
