"""工作台：消费渠道默认、工作目录登记、备注、消费审计。"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.infrastructure.repositories import ResourceRepository
from app.library.infrastructure.orm import ConsumptionEventRow, FileRow, ResourceRow, ResourceTodoRow
from app.library.infrastructure.resource_query import apply_privacy
from app.settings.domain.constants import KEY_CONSUME, KEY_SYSTEM
from app.settings.application import kv as settings_kv
from app.library.domain.media_types import FILE_ROLE_PRIMARY
from app.library.domain.models import (
    Resource,
    ResourceStatus,
    ResourceType,
    StorageKind,
)
from app.shared.runtime_paths import stored_library_path_variants

ChannelMode = str
MODES = ("embedded", "system", "command", "workbench")
WORK_MODES = ("workbench", "system", "command")

DEFAULT_MODE: dict[str, str] = {
    "image": "embedded",
    "video": "embedded",
    "anime": "embedded",
    "av": "embedded",
    "audio": "embedded",
    "model": "embedded",
    "novel": "system",
    "comic": "embedded",
    "game": "system",
    "work_directory": "workbench",
}


def normalize_channels(raw: dict | None) -> dict[str, dict[str, str]]:
    """缺省补默认；非法 mode 回退。工作目录不能选内嵌预览。"""
    source = raw if isinstance(raw, dict) else {}
    out: dict[str, dict[str, str]] = {}
    for type_name, default in DEFAULT_MODE.items():
        item = source.get(type_name)
        mode = item.get("mode") if isinstance(item, dict) else None
        allowed = WORK_MODES if type_name == "work_directory" else ("embedded", "system", "command")
        if mode not in allowed:
            mode = default
        command = ""
        if isinstance(item, dict) and isinstance(item.get("command"), str):
            command = item["command"].strip()
        out[type_name] = {"mode": mode, "command": command}
    return out


async def load_channels(session: AsyncSession) -> dict[str, dict[str, str]]:
    raw = await settings_kv.get_json(session, KEY_CONSUME)
    stored = raw.get("channels") if isinstance(raw.get("channels"), dict) else raw
    return normalize_channels(stored if isinstance(stored, dict) else {})


async def save_channels(session: AsyncSession, channels: dict) -> dict[str, dict[str, str]]:
    normalized = normalize_channels(channels)
    await settings_kv.put_json(session, KEY_CONSUME, {"channels": normalized})
    return normalized

# 保存系统设置
async def save_system_settings(session: AsyncSession, settings: dict) -> dict:
    await settings_kv.put_json(session, KEY_SYSTEM, settings)
    return settings

async def add_work_directory(session: AsyncSession, raw_path: str) -> Resource:
    folder = Path(raw_path)
    if not folder.is_dir():
        raise ValueError("path is not a directory")
    resolved = str(folder.resolve())
    repo = ResourceRepository(session)
    existing = await _work_directory_at(session, resolved)
    if existing is not None and existing.id is not None:
        if existing.status == ResourceStatus.ACTIVE:
            raise ValueError("directory already added")
        if existing.is_trashed:
            existing.restore()
        elif existing.is_lost:
            existing.status = ResourceStatus.ACTIVE
            existing._touch()
        else:
            raise ValueError("directory already added")
        updated = await repo.update(existing.id, existing)
        assert updated is not None
        return updated
    created = await repo.create(
        Resource(
            type=ResourceType.WORK_DIRECTORY,
            storage_kind=StorageKind.INDEXED,
            title=folder.name or resolved,
            status=ResourceStatus.ACTIVE,
            extra={"importSourcePath": resolved},
        ),
        commit=False,
    )
    assert created.id is not None
    await repo.add_file(
        created.id,
        path=resolved,
        sha256=None,
        size=None,
        format_=None,
        role=FILE_ROLE_PRIMARY,
        commit=True,
    )
    got = await repo.get(created.id)
    assert got is not None
    return got


async def _work_directory_at(session: AsyncSession, resolved: str) -> Resource | None:
    stmt = (
        select(ResourceRow.id)
        .join(FileRow, FileRow.resource_id == ResourceRow.id)
        .where(
            FileRow.path.in_(stored_library_path_variants(resolved)),
            FileRow.role == FILE_ROLE_PRIMARY,
            ResourceRow.type == ResourceType.WORK_DIRECTORY.value,
        )
        .limit(1)
    )
    resource_id = await session.scalar(stmt)
    if resource_id is None:
        return None
    return await ResourceRepository(session).get(int(resource_id))


def _notes(resource: Resource) -> list[dict]:
    raw = resource.extra.get("workNotes")
    if not isinstance(raw, list):
        return []
    return [item for item in raw if isinstance(item, dict) and isinstance(item.get("id"), str)]


async def add_work_note(session: AsyncSession, resource_id: int, title: str, content: str) -> Resource | None:
    repo = ResourceRepository(session)
    resource = await repo.get(resource_id)
    if resource is None or resource.type != ResourceType.WORK_DIRECTORY or resource.id is None:
        return None
    notes = _notes(resource)
    notes.append(
        {
            "id": uuid.uuid4().hex[:12],
            "title": title.strip(),
            "content": content.strip(),
        }
    )
    resource.extra["workNotes"] = notes
    resource._touch()
    return await repo.update(resource.id, resource)


async def delete_work_note(session: AsyncSession, resource_id: int, note_id: str) -> Resource | None:
    repo = ResourceRepository(session)
    resource = await repo.get(resource_id)
    if resource is None or resource.type != ResourceType.WORK_DIRECTORY or resource.id is None:
        return None
    resource.extra["workNotes"] = [item for item in _notes(resource) if item.get("id") != note_id]
    resource._touch()
    return await repo.update(resource.id, resource)


async def record_consumption(session: AsyncSession, resource_id: int, action: str) -> None:
    repo = ResourceRepository(session)
    if await repo.get(resource_id) is None:
        raise ValueError("resource not found")
    session.add(
        ConsumptionEventRow(
            resource_id=resource_id,
            action=action[:32],
            created_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        )
    )
    await session.commit()


async def active_work(session: AsyncSession, limit: int = 10) -> list[Resource]:
    cutoff = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
    open_ids = select(ResourceTodoRow.resource_id).where(ResourceTodoRow.done == 0)
    recent_open = select(ConsumptionEventRow.resource_id).where(ConsumptionEventRow.created_at >= cutoff)
    stmt = apply_privacy(
        select(ResourceRow)
        .where(
            ResourceRow.type == ResourceType.WORK_DIRECTORY.value,
            ResourceRow.status == ResourceStatus.ACTIVE.value,
            or_(
                ResourceRow.id.in_(open_ids),
                ResourceRow.updated_at >= cutoff,
                ResourceRow.id.in_(recent_open),
            ),
        )
        .order_by(ResourceRow.updated_at.desc())
        .limit(limit)
    )
    rows = (await session.execute(stmt)).scalars().all()
    repo = ResourceRepository(session)
    return await repo.attach_listed([_row(row) for row in rows])


def _row(row: ResourceRow) -> Resource:
    from app.library.infrastructure.repositories import orm_to_resource

    return orm_to_resource(row)


async def recent_game_launches(session: AsyncSession):
    latest = func.max(ConsumptionEventRow.created_at)
    query = (
        select(ResourceRow.id, ResourceRow.title, latest.label("last_launch"),
               func.count(ConsumptionEventRow.id).label("launch_count"))
        .join(ConsumptionEventRow, ResourceRow.id == ConsumptionEventRow.resource_id)
        .where(ResourceRow.type == ResourceType.GAME.value, ResourceRow.status == ResourceStatus.ACTIVE.value,
               ConsumptionEventRow.action == "game-launch")
        .group_by(ResourceRow.id, ResourceRow.title)
        .order_by(latest.desc(), func.max(ConsumptionEventRow.id).desc()).limit(20)
    )
    query = apply_privacy(query)
    return (await session.execute(query)).mappings().all()


async def recent_consumption(session: AsyncSession, limit: int = 10) -> list[dict]:
    stmt = apply_privacy(
        select(ConsumptionEventRow, ResourceRow)
        .join(ResourceRow, ResourceRow.id == ConsumptionEventRow.resource_id)
        .order_by(ConsumptionEventRow.id.desc())
        .limit(limit)
    )
    found = (await session.execute(stmt)).all()
    repo = ResourceRepository(session)
    resources = await repo.attach_listed([_row(resource) for _event, resource in found])
    await repo.attach_primary_files(resources)
    by_id = {
        resource.id: resource
        for resource in resources
        if resource.id is not None
    }
    items: list[dict] = []
    for event, resource_row in found:
        resource = by_id.get(resource_row.id)
        primary = next(
            (file for file in (resource.files if resource else []) if file.role == FILE_ROLE_PRIMARY),
            None,
        )
        items.append(
            {
                "id": event.id,
                "resource_id": event.resource_id,
                "title": resource_row.title,
                "type": resource_row.type,
                "action": event.action,
                "thumbnail_path": resource.thumbnail_path if resource else None,
                "duration": primary.duration if primary else None,
                "format": primary.format if primary else None,
                "created_at": event.created_at,
            }
        )
    return items
