"""库健康深度巡检：元数据重探测、重复标题、打开所在目录。"""

from __future__ import annotations

import subprocess
from pathlib import Path

from fastapi import APIRouter, Depends, Query
from pydantic import Field
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.media_probe import probe_media
from app.library.domain.models import ResourceType
from app.library.infrastructure.orm import FileRow, ResourceRow
from app.shared.db.db import get_session
from app.shared.models import ApiModel, StrictApiModel

router = APIRouter(tags=["library-health-deep"])

_DEEP_TYPES = (
    ResourceType.IMAGE,
    ResourceType.VIDEO,
    ResourceType.ANIME,
    ResourceType.AV,
    ResourceType.AUDIO,
)


class ReprocessResult(ApiModel):
    processed: int
    metadata: int
    missing: int


class DuplicateTitleGroup(ApiModel):
    type: str
    key: str
    count: int
    titles: list[str]


class OpenFolderRequest(StrictApiModel):
    resource_id: int = Field(ge=1)


class OpenFolderResult(ApiModel):
    opened: bool


@router.post("/health/reprocess", response_model=ReprocessResult)
async def reprocess(
    limit: int = Query(50, ge=1, le=500),
    session: AsyncSession = Depends(get_session),
) -> ReprocessResult:
    rows = (
        await session.execute(
            select(ResourceRow.id, ResourceRow.type, FileRow.id, FileRow.path)
            .join(FileRow, FileRow.resource_id == ResourceRow.id)
            .where(
                FileRow.role == "primary",
                ResourceRow.type.in_(_DEEP_TYPES),
                (FileRow.width.is_(None))
                | (FileRow.duration.is_(None))
                | (FileRow.icc_profile.is_(None)),
            )
            .limit(limit)
        )
    ).all()
    processed = metadata = missing = 0
    for _rid, type_, file_id, raw_path in rows:
        path = Path(raw_path)
        processed += 1
        if not path.exists():
            missing += 1
            continue
        fields = probe_media(type_, path)
        values = {
            key: value
            for key, value in vars(fields).items()
            if value is not None
        }
        if not values:
            missing += 1
            continue
        await session.execute(update(FileRow).where(FileRow.id == file_id).values(**values))
        metadata += 1
    await session.commit()
    return ReprocessResult(processed=processed, metadata=metadata, missing=missing)


@router.get("/health/duplicates", response_model=list[DuplicateTitleGroup])
async def duplicates(session: AsyncSession = Depends(get_session)) -> list[DuplicateTitleGroup]:
    rows = (
        await session.execute(
            select(ResourceRow.type, func.lower(ResourceRow.title), func.count())
            .where(ResourceRow.status == "active")
            .group_by(ResourceRow.type, func.lower(ResourceRow.title))
            .having(func.count() > 1)
            .order_by(func.count().desc())
            .limit(50)
        )
    ).all()
    result: list[DuplicateTitleGroup] = []
    for type_, key, count in rows:
        titles = (
            await session.scalars(
                select(ResourceRow.title)
                .where(
                    ResourceRow.type == type_,
                    func.lower(ResourceRow.title) == key,
                    ResourceRow.status == "active",
                )
                .limit(20)
            )
        ).all()
        result.append(
            DuplicateTitleGroup(
                type=type_.value if hasattr(type_, "value") else str(type_),
                key=key,
                count=count,
                titles=[str(title) for title in titles],
            )
        )
    return result


@router.post("/health/open-folder", response_model=OpenFolderResult)
async def open_folder(
    body: OpenFolderRequest,
    session: AsyncSession = Depends(get_session),
) -> OpenFolderResult:
    path = await session.scalar(
        select(FileRow.path).where(
            FileRow.resource_id == body.resource_id, FileRow.role == "primary"
        )
    )
    if not path:
        return OpenFolderResult(opened=False)
    target = Path(path)
    if not target.exists():
        return OpenFolderResult(opened=False)
    try:
        subprocess.Popen(["explorer.exe", f"/select,{target}"])  # noqa: S603
    except OSError:
        return OpenFolderResult(opened=False)
    return OpenFolderResult(opened=True)
