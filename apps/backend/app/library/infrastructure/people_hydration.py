"""Person projection helpers (split out to keep the repository file small)."""

from __future__ import annotations

from sqlalchemy import and_, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.domain.media_types import FILE_ROLE_THUMBNAIL
from app.library.domain.models import Person, ResourceStatus
from app.library.infrastructure.media_paths import file_content_url as _file_content_url
from app.library.infrastructure.orm import (
    FileRow,
    PersonAliasRow,
    PersonRow,
    ResourceCreditRow,
    ResourceRow,
)


async def hydrate_persons(
    session: AsyncSession,
    rows: list[PersonRow],
    resource_type: str | None = None,
) -> list[Person]:
    if not rows:
        return []
    ids = [row.id for row in rows]
    aliases: dict[int, list[str]] = {}
    for person_id, alias in (await session.execute(
        select(PersonAliasRow.person_id, PersonAliasRow.alias)
        .where(PersonAliasRow.person_id.in_(ids))
        .order_by(PersonAliasRow.alias)
    )).all():
        aliases.setdefault(int(person_id), []).append(alias)
    counts = {
        int(person_id): int(count)
        for person_id, count in (await session.execute(
            select(PersonRow.id, func.count(func.distinct(ResourceCreditRow.resource_id)))
            .join(ResourceCreditRow, ResourceCreditRow.creator_id == PersonRow.creator_id)
            .join(ResourceRow, ResourceRow.id == ResourceCreditRow.resource_id)
            .where(
                PersonRow.id.in_(ids),
                ResourceCreditRow.role == "performer",
                ResourceRow.status == ResourceStatus.ACTIVE.value,
                *([ResourceRow.type == resource_type] if resource_type else []),
            )
            .group_by(PersonRow.id)
        )).all()
    }
    cover_ids = {row.cover_resource_id for row in rows if row.cover_resource_id is not None}
    explicit_thumbs: dict[int, int] = {}
    if cover_ids:
        for resource_id, file_id in (await session.execute(
            select(FileRow.resource_id, FileRow.id).where(
                FileRow.resource_id.in_(cover_ids),
                FileRow.role == FILE_ROLE_THUMBNAIL,
            )
        )).all():
            explicit_thumbs[int(resource_id)] = int(file_id)
    latest: dict[int, tuple[int, int]] = {}
    for person_id, resource_id, file_id in (await session.execute(
        select(PersonRow.id, ResourceRow.id, FileRow.id)
        .join(ResourceCreditRow, ResourceCreditRow.creator_id == PersonRow.creator_id)
        .join(ResourceRow, ResourceRow.id == ResourceCreditRow.resource_id)
        .join(FileRow, and_(
            FileRow.resource_id == ResourceRow.id,
            FileRow.role == FILE_ROLE_THUMBNAIL,
        ))
        .where(
            PersonRow.id.in_(ids),
            ResourceCreditRow.role == "performer",
            ResourceRow.status == ResourceStatus.ACTIVE.value,
            *([ResourceRow.type == resource_type] if resource_type else []),
        )
        .order_by(PersonRow.id, desc(ResourceRow.created_at))
    )).all():
        latest.setdefault(int(person_id), (int(resource_id), int(file_id)))
    result: list[Person] = []
    for row in rows:
        cover = None
        if row.cover_resource_id is not None and row.cover_resource_id in explicit_thumbs:
            cover = _file_content_url(row.cover_resource_id, explicit_thumbs[row.cover_resource_id])
        elif row.id in latest:
            resource_id, file_id = latest[row.id]
            cover = _file_content_url(resource_id, file_id)
        result.append(
            Person(
                id=row.id,
                name=row.name,
                description=row.description,
                cover_resource_id=row.cover_resource_id,
                cover_path=cover,
                aliases=aliases.get(row.id, []),
                resource_count=counts.get(row.id, 0),
                created_at=row.created_at,
                updated_at=row.updated_at,
            )
        )
    return result
