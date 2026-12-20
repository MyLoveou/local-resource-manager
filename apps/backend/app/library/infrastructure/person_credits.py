"""Cast credit helpers shared by person repositories."""

from __future__ import annotations

from sqlalchemy import delete, exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.infrastructure.creator_store import (
    ensure_creator_for_person,
    merge_creators,
    sync_person_credits,
)
from app.library.infrastructure.orm import (
    CreatorRow,
    PersonRow,
    ResourceCreditRow,
    ResourcePersonRow,
    ResourceRow,
)


def person_type_filter(resource_type: str):
    """扮演者列表按资源类型过滤：来自 performer 署名。"""

    return exists(
        select(ResourceCreditRow.resource_id)
        .join(ResourceRow, ResourceRow.id == ResourceCreditRow.resource_id)
        .where(
            ResourceCreditRow.creator_id == PersonRow.creator_id,
            ResourceCreditRow.role == "performer",
            ResourceRow.type == resource_type,
            ResourceRow.status == "active",
        )
    )


async def create_person_creator(
    session: AsyncSession, person: PersonRow
) -> None:
    await session.flush()
    await ensure_creator_for_person(session, person)


async def apply_person_patch(
    session: AsyncSession,
    person: PersonRow,
    values: dict,
    old_description: str | None,
) -> None:
    creator = await ensure_creator_for_person(session, person)
    if "name" in values and values["name"] is not None:
        creator.name = person.name
        creator.updated_at = person.updated_at
    if "description" in values and (
        not creator.bio or creator.bio == (old_description or "")
    ):
        creator.bio = person.description or ""
        creator.updated_at = person.updated_at


async def delete_person_creator(
    session: AsyncSession, person: PersonRow
) -> None:
    creator = (
        await session.get(CreatorRow, person.creator_id)
        if person.creator_id is not None
        else None
    )
    await session.delete(person)
    if creator is not None:
        await session.delete(creator)


async def merge_person_creators(
    session: AsyncSession, target: PersonRow, source: PersonRow
) -> None:
    target_creator = await ensure_creator_for_person(session, target)
    source_creator = await ensure_creator_for_person(session, source)
    await merge_creators(session, target_creator.id, source_creator.id)


async def characters_for_resource(
    session: AsyncSession, resource_id: int
) -> dict[int, str | None]:
    rows = (
        await session.execute(
            select(ResourcePersonRow.person_id, ResourcePersonRow.character).where(
                ResourcePersonRow.resource_id == resource_id
            )
        )
    ).all()
    return {int(person_id): character for person_id, character in rows}


async def set_resource_persons(
    session: AsyncSession,
    resource_id: int,
    person_ids: list[int],
    *,
    commit: bool = True,
) -> None:
    existing = await characters_for_resource(session, resource_id)
    await session.execute(
        delete(ResourcePersonRow).where(ResourcePersonRow.resource_id == resource_id)
    )
    for person_id in dict.fromkeys(person_ids):
        session.add(
            ResourcePersonRow(
                resource_id=resource_id,
                person_id=person_id,
                character=existing.get(person_id),
            )
        )
    await session.flush()
    # performer 署名的真源是 resource_credits；resource_persons 只做兼容关联/角色展示。
    await sync_person_credits(session, [resource_id])
    if commit:
        await session.commit()
    else:
        await session.flush()
