"""Snapshots for explicitly confirmed series imports."""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.series_plan import ExplainedPlan, PlannedItem
from app.library.infrastructure.import_job_store import ImportJobState


class ChangedImportSource(RuntimeError):
    pass


class ExpiredImportPlan(RuntimeError):
    pass


def source_manifest(root: Path) -> dict[str, tuple[int, int]]:
    manifest = {}
    for path in root.rglob('*'):
        if path.is_file():
            try:
                stat = path.stat()
            except FileNotFoundError:
                continue
            manifest[path.relative_to(root).as_posix()] = (stat.st_size, stat.st_mtime_ns)
    return manifest


@dataclass(frozen=True)
class ConfirmedImport:
    root: str
    resource_type: str
    title: str
    explained: ExplainedPlan
    manifest: dict[str, tuple[int, int]]
    digests: dict[str, str]
    source_files: tuple[str, ...] = ()
    confirmable: bool = True

    def changed_files(self) -> list[str]:
        root = Path(self.root)
        current = source_manifest(root)
        return sorted(
            path for path in self.manifest.keys() | current.keys()
            if self.manifest.get(path) != current.get(path)
        )


async def verify_source(plan: ConfirmedImport | None, job: ImportJobState) -> None:
    if plan and (changed := await asyncio.to_thread(plan.changed_files)):
        job.code = 'plan_source_changed'
        job.details = changed
        raise ChangedImportSource('导入源已变化，请重新预览')


def verify_digest(plan: ConfirmedImport | None, job: ImportJobState, path: Path, digest: str) -> None:
    if plan is None:
        return
    relative = path.relative_to(plan.root).as_posix()
    if plan.digests.get(relative) != digest:
        job.code = 'plan_source_changed'
        job.details = [relative]
        raise ChangedImportSource('导入源已变化，请重新预览')


def reject_plan_conflict(plan: ConfirmedImport | None, job: ImportJobState, path: Path) -> None:
    if plan is not None:
        job.code = 'plan_duplicate'
        job.details = [path.relative_to(plan.root).as_posix()]
        raise ChangedImportSource('预览后发现入库冲突，请重新预览')


async def save_plan(session: AsyncSession, plan: ConfirmedImport, *, replaces: str | None = None) -> str:
    plan_id = uuid4().hex
    now = int(time.time())
    await session.execute(text('DELETE FROM import_plans WHERE expires_at <= :now'), {'now': now})
    if replaces is not None:
        deleted = await session.execute(text('DELETE FROM import_plans WHERE id = :id'), {'id': replaces})
        if not deleted.rowcount:
            raise ExpiredImportPlan("预览已更新或过期，请重新选择目录")
    await session.execute(
        text('INSERT INTO import_plans (id, expires_at, payload) VALUES (:id, :expires, :payload)'),
        {'id': plan_id, 'expires': now + 30 * 60, 'payload': json.dumps(asdict(plan), default=str)},
    )
    await session.commit()
    return plan_id


async def load_plan(session: AsyncSession, plan_id: str) -> ConfirmedImport | None:
    payload = await session.scalar(
        text('SELECT payload FROM import_plans WHERE id = :id AND expires_at > :now'),
        {'id': plan_id, 'now': int(time.time())},
    )
    if payload is None:
        return None
    data = json.loads(payload)
    explained = data.pop('explained')
    explained['items'] = tuple(
        PlannedItem(**{**item, 'src': Path(item['src'])}) for item in explained['items']
    )
    explained['details'] = tuple(explained['details'])
    data['manifest'] = {path: tuple(stat) for path, stat in data['manifest'].items()}
    return ConfirmedImport(explained=ExplainedPlan(**explained), **data)


async def consume_plan(session: AsyncSession, plan_id: str) -> bool:
    result = await session.execute(
        text('DELETE FROM import_plans WHERE id = :id AND expires_at > :now RETURNING id'),
        {'id': plan_id, 'now': int(time.time())},
    )
    consumed = result.scalar_one_or_none() is not None
    await session.commit()
    return consumed
