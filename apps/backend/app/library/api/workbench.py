"""工作目录与消费记录。"""

from __future__ import annotations

import asyncio
import os
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.workbench import (
    add_work_directory,
    add_work_note,
    delete_work_note,
    recent_game_launches,
    record_consumption,
)
from app.library.domain.models import Resource, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.db import get_session
from app.shared.models import ApiModel, StrictApiModel

router = APIRouter(tags=["library-workbench"])


class GameLaunchSummary(ApiModel):
    id: int
    title: str
    last_launch: str
    launch_count: int


@router.get("/games/recent-launches", response_model=list[GameLaunchSummary])
async def game_launches(session: AsyncSession = Depends(get_session)):
    return await recent_game_launches(session)


class WorkDirectoryCreate(StrictApiModel):
    path: str = Field(min_length=1)


class WorkNoteCreate(StrictApiModel):
    title: str = ""
    content: str = ""


class ConsumptionCreate(StrictApiModel):
    resource_id: int
    action: str = "open"


class WorkTreeEntry(ApiModel):
    name: str
    path: str
    is_dir: bool
    size: int | None = None
    modified: str | None = None
    children: list['WorkTreeEntry'] = Field(default_factory=list)


class WorkTreeOut(ApiModel):
    root: str
    entries: list[WorkTreeEntry] = Field(default_factory=list)
    truncated: bool = False


def _scan_tree(root: Path, max_entries: int = 400, max_depth: int = 3) -> WorkTreeOut:
    count = 0
    truncated = False

    def walk(folder: Path, depth: int) -> list[WorkTreeEntry]:
        nonlocal count, truncated
        if depth > max_depth or count >= max_entries:
            truncated = truncated or count >= max_entries
            return []
        try:
            with os.scandir(folder) as scan:
                items = sorted(
                    scan,
                    key=lambda item: (not item.is_dir(follow_symlinks=False), item.name.lower()),
                )
        except OSError:
            return []
        result: list[WorkTreeEntry] = []
        for item in items:
            if count >= max_entries:
                truncated = True
                break
            count += 1
            try:
                stat = item.stat(follow_symlinks=False)
                size = None if item.is_dir(follow_symlinks=False) else int(stat.st_size)
                modified = datetime.fromtimestamp(stat.st_mtime).isoformat(timespec='seconds')
            except OSError:
                size = None
                modified = None
            is_dir = item.is_dir(follow_symlinks=False)
            result.append(
                WorkTreeEntry(
                    name=item.name,
                    path=item.path,
                    is_dir=is_dir,
                    size=size,
                    modified=modified,
                    children=walk(Path(item.path), depth + 1) if is_dir else [],
                )
            )
        return result

    return WorkTreeOut(root=str(root), entries=walk(root, 1), truncated=truncated)


@router.get('/resources/{resource_id}/tree', response_model=WorkTreeOut)
async def work_directory_tree(
    resource_id: int,
    session: AsyncSession = Depends(get_session),
) -> WorkTreeOut:
    resource = await ResourceRepository(session).get(resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail='resource not found')
    if resource.type is not ResourceType.WORK_DIRECTORY:
        raise HTTPException(status_code=422, detail='resource is not a work directory')
    raw = (resource.extra or {}).get('importSourcePath')
    if not isinstance(raw, str) or not raw:
        raise HTTPException(status_code=404, detail='directory not found')
    root = Path(raw)
    if not root.is_dir():
        raise HTTPException(status_code=404, detail='directory not found')
    return await asyncio.to_thread(_scan_tree, root)


class WorkConfigOut(ApiModel):
    resource_id: int
    status: str = "active"
    priority: str = "medium"
    notes: str = ""
    last_path: str = ""


class WorkConfigIn(StrictApiModel):
    status: str = "active"
    priority: str = "medium"
    notes: str = ""
    last_path: str = ""


_WORK_STATUSES = {"active", "paused", "done", "archived"}
_WORK_PRIORITIES = {"low", "medium", "high"}


def _work_config(resource: Resource) -> WorkConfigOut:
    assert resource.id is not None
    raw = (resource.extra or {}).get("workProject")
    data = dict(raw) if isinstance(raw, dict) else {}
    return WorkConfigOut(
        resource_id=resource.id,
        status=str(data.get("status") or "active"),
        priority=str(data.get("priority") or "medium"),
        notes=str(data.get("notes") or ""),
        last_path=str(data.get("lastPath") or ""),
    )


@router.get('/resources/{resource_id}/work-config', response_model=WorkConfigOut)
async def get_work_config(
    resource_id: int,
    session: AsyncSession = Depends(get_session),
) -> WorkConfigOut:
    resource = await ResourceRepository(session).get(resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail='resource not found')
    if resource.type is not ResourceType.WORK_DIRECTORY:
        raise HTTPException(status_code=422, detail='resource is not a work directory')
    return _work_config(resource)


@router.put('/resources/{resource_id}/work-config', response_model=WorkConfigOut)
async def put_work_config(
    resource_id: int,
    body: WorkConfigIn,
    session: AsyncSession = Depends(get_session),
) -> WorkConfigOut:
    if body.status not in _WORK_STATUSES:
        raise HTTPException(status_code=422, detail='invalid work status')
    if body.priority not in _WORK_PRIORITIES:
        raise HTTPException(status_code=422, detail='invalid work priority')
    if len(body.notes) > 4000:
        raise HTTPException(status_code=422, detail='notes too long')
    resources = ResourceRepository(session)
    resource = await resources.get(resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail='resource not found')
    if resource.type is not ResourceType.WORK_DIRECTORY:
        raise HTTPException(status_code=422, detail='resource is not a work directory')
    extra = dict(resource.extra or {})
    extra['workProject'] = {
        'status': body.status,
        'priority': body.priority,
        'notes': body.notes.strip(),
        'lastPath': body.last_path.strip(),
    }
    resource.extra = extra
    updated = await resources.update(resource_id, resource)
    if updated is None:
        raise HTTPException(status_code=404, detail='resource not found')
    return _work_config(updated)


@router.post("/work-directories", response_model=Resource, status_code=201)
async def create_work_directory(
    body: WorkDirectoryCreate,
    session: AsyncSession = Depends(get_session),
) -> Resource:
    try:
        return await add_work_directory(session, body.path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/resources/{resource_id}/notes", response_model=Resource)
async def create_note(
    resource_id: int,
    body: WorkNoteCreate,
    session: AsyncSession = Depends(get_session),
) -> Resource:
    if not body.content.strip() and not body.title.strip():
        raise HTTPException(status_code=400, detail="empty note")
    resource = await add_work_note(session, resource_id, body.title, body.content)
    if resource is None:
        raise HTTPException(status_code=404, detail="resource not found")
    return resource


@router.delete("/resources/{resource_id}/notes/{note_id}", response_model=Resource)
async def remove_note(
    resource_id: int,
    note_id: str,
    session: AsyncSession = Depends(get_session),
) -> Resource:
    resource = await delete_work_note(session, resource_id, note_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="resource not found")
    return resource


@router.post("/consumptions")
async def create_consumption(
    body: ConsumptionCreate,
    session: AsyncSession = Depends(get_session),
) -> dict[str, bool]:
    try:
        await record_consumption(session, body.resource_id, body.action or "open")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"ok": True}
