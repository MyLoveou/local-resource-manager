"""Cast credit helpers shared by person repositories."""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.infrastructure.orm import ResourcePersonRow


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
    if commit:
        await session.commit()
    else:
        await session.flush()
