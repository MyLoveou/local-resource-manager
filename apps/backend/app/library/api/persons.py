"""Cosplayer/person API."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.schemas import (
    PersonCreate,
    PersonList,
    PersonMergeRequest,
    PersonPatch,
)
from app.library.domain.credits import roles_in_group
from app.library.domain.models import CharacterBrief, Person, ResourceType
from app.library.infrastructure.orm import (
    PersonRow,
    ResourceCreditRow,
    ResourcePersonRow,
    ResourceRow,
)
from app.library.infrastructure.repositories import PersonRepository
from app.library.infrastructure.resource_query import apply_privacy
from app.shared.db.db import get_session

router = APIRouter(prefix="/persons", tags=["library-persons"])


def _repo(session: AsyncSession = Depends(get_session)) -> PersonRepository:
    return PersonRepository(session)


@router.get("", response_model=PersonList)
async def list_persons(
    q: str | None = Query(default=None, max_length=200),
    resource_type: ResourceType | None = Query(default=None, alias="type"),
    repo: PersonRepository = Depends(_repo),
) -> PersonList:
    return PersonList(
        items=await repo.list(q, resource_type=resource_type.value if resource_type else None)
    )


@router.get("/{person_id}", response_model=Person)
async def get_person(
    person_id: int,
    repo: PersonRepository = Depends(_repo),
) -> Person:
    person = await repo.get(person_id)
    if person is None:
        raise HTTPException(status_code=404, detail="person not found")
    return person


@router.get("/{person_id}/characters", response_model=list[CharacterBrief])
async def person_characters(
    person_id: int,
    repo: PersonRepository = Depends(_repo),
) -> list[CharacterBrief]:
    if await repo.get(person_id) is None:
        raise HTTPException(status_code=404, detail="person not found")
    return await repo.characters_for_person(person_id)


@router.get("/{person_id}/credits")
async def person_credits(
    person_id: int,
    session: AsyncSession = Depends(get_session),
):
    """扮演者详情：关联的 active 作品，按类型分组并标注角色名。"""
    person = await session.get(PersonRow, person_id)
    if person is None:
        raise HTTPException(status_code=404, detail="person not found")
    stmt = (
        select(
            ResourceRow.id,
            ResourceRow.title,
            ResourceRow.type,
            ResourceCreditRow.role,
            ResourceCreditRow.credit,
            ResourcePersonRow.role,
            ResourcePersonRow.character,
            ResourcePersonRow.person_id,
        )
        .join(ResourceCreditRow, ResourceCreditRow.resource_id == ResourceRow.id)
        .outerjoin(
            ResourcePersonRow,
            and_(
                ResourcePersonRow.resource_id == ResourceRow.id,
                ResourcePersonRow.person_id == person_id,
            ),
        )
        .where(
            ResourceCreditRow.creator_id == person.creator_id,
            ResourceCreditRow.role.in_(roles_in_group("performing")),
            ResourceRow.status == "active",
        )
        .order_by(ResourceRow.type, ResourceRow.title, ResourceRow.id, ResourceCreditRow.role)
    )
    stmt = apply_privacy(stmt)
    rows = (await session.execute(stmt)).all()
    groups: dict[str, list[dict]] = {}
    seen: set[int] = set()
    for resource_id, title, type_, credit_role, _credit, role, character, legacy_pid in rows:
        if int(resource_id) in seen:
            continue
        seen.add(int(resource_id))
        groups.setdefault(type_, []).append(
            {
                "id": resource_id,
                "title": title,
                "type": type_,
                # 兼容旧界面：有 resource_persons 关联时沿用它的展示角色名（可为空）；
                # 只有通用署名时退回 credit.role。
                "role": role if legacy_pid is not None else credit_role,
                "character": character if legacy_pid is not None else None,
                "creditRole": credit_role,
            }
        )
    return {
        "id": person_id,
        "name": person.name,
        "count": len(seen),
        "groups": [
            {"type": type_, "items": items}
            for type_, items in groups.items()
        ],
    }


@router.post("", response_model=Person)
async def create_person(
    body: PersonCreate,
    repo: PersonRepository = Depends(_repo),
) -> Person:
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="name required")
    return await repo.create(name, body.description, body.cover_resource_id, body.aliases)


@router.patch("/{person_id}", response_model=Person)
async def patch_person(
    person_id: int,
    body: PersonPatch,
    repo: PersonRepository = Depends(_repo),
) -> Person:
    values = body.model_dump(exclude_unset=True)
    if "name" in values and not str(values["name"] or "").strip():
        raise HTTPException(status_code=422, detail="name required")
    updated = await repo.update(person_id, **values)
    if updated is None:
        raise HTTPException(status_code=404, detail="person not found")
    return updated


@router.delete("/{person_id}", status_code=204)
async def delete_person(
    person_id: int,
    repo: PersonRepository = Depends(_repo),
) -> None:
    if not await repo.delete(person_id):
        raise HTTPException(status_code=404, detail="person not found")


@router.post("/{person_id}/merge", response_model=Person)
async def merge_person(
    person_id: int,
    body: PersonMergeRequest,
    repo: PersonRepository = Depends(_repo),
) -> Person:
    if person_id == body.source_id:
        raise HTTPException(status_code=422, detail="cannot merge into itself")
    merged = await repo.merge(person_id, body.source_id)
    if merged is None:
        raise HTTPException(status_code=404, detail="person not found")
    return merged
