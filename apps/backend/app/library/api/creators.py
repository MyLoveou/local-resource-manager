"""通用创作者（creators）与资源署名（resource_credits）的统一 API。

作者页/扮演者页/艺术家页的旧路由保留为兼容 adapter；新代码可直接使用这里：
- GET  /library/creators?q=&group=&role=&type=&limit=&offset=
- GET  /library/creators/capabilities
- POST/PATCH/DELETE /library/creators[/{id}]，POST /library/creators/{id}/merge
- GET/PUT /library/resources/{id}/credits
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.creator_queries import (
    ALL_ROLES as _ALL_ROLES,
    GROUP_ORDER as _GROUP_ORDER,
    aggregate_credit_stats as _aggregate,
    any_credit_exists as _any_credit_exists,
    summary_from_stats as _to_summary,
    visible_credit_exists as _visible_credit_exists,
)
from app.library.application.creator_schemas import (
    CreatorCapabilitiesOut,
    CreatorCreate,
    CreatorCreditGroup,
    CreatorCreditItem,
    CreatorDetail,
    CreatorList,
    CreatorMergeRequest,
    CreatorUpdate,
    CreditRoleGroupOut,
    CreditRoleOut,
    ResourceCreditInput,
    ResourceCreditOut,
    ResourceCreditsOut,
    ResourceCreditsPut,
    TypeCreditCapabilityOut,
)
from app.library.domain.credits import (
    CREDIT_ROLES,
    ROLE_BY_KEY,
    ROLE_GROUPS,
    group_of_role,
    is_known_group,
    is_known_role,
    roles_in_group,
)
from app.library.domain.models import ResourceType
from app.library.domain.type_profile import TYPE_PROFILES, roles_for_type
from app.library.infrastructure.creator_audio_store import ensure_audio_artist_for_creator
from app.library.infrastructure.creator_store import (
    find_creator_by_mbid,
    links_json,
    merge_creators,
    replace_resource_credits,
)
from app.library.infrastructure.orm import (
    CreatorRow,
    PersonRow,
    ResourceCreditRow,
    ResourceRow,
)
from app.library.infrastructure.orm_audio import AudioArtistRow
from app.library.infrastructure.resource_query import apply_privacy
from app.shared.db.db import get_session
from app.shared.utils.time import db_now

router = APIRouter(tags=["library-creators"])

_MAX_PAGE = 200


def _resolve_roles(group: str | None, role: str | None) -> tuple[str, ...] | None:
    clean_group = (group or "").strip() or None
    clean_role = (role or "").strip() or None
    if clean_group and not is_known_group(clean_group):
        raise HTTPException(status_code=422, detail="unknown credit role group")
    if clean_role and not is_known_role(clean_role):
        raise HTTPException(status_code=422, detail="unknown credit role")
    if clean_role and clean_group and group_of_role(clean_role) != clean_group:
        return ()
    if clean_role:
        return (clean_role,)
    if clean_group:
        return roles_in_group(clean_group)
    return _ALL_ROLES


async def _credits_out(session: AsyncSession, resource_id: int) -> ResourceCreditsOut:
    resource = await session.get(ResourceRow, resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="resource not found")
    rows = (
        await session.execute(
            select(ResourceCreditRow, CreatorRow.name)
            .join(CreatorRow, CreatorRow.id == ResourceCreditRow.creator_id)
            .where(ResourceCreditRow.resource_id == resource_id)
            .order_by(
                ResourceCreditRow.position,
                ResourceCreditRow.creator_id,
                ResourceCreditRow.role,
            )
        )
    ).all()
    return ResourceCreditsOut(
        resource_id=resource_id,
        author=resource.author,
        credits=[
            ResourceCreditOut(
                creator_id=int(credit.creator_id),
                creator_name=name,
                role=credit.role,
                position=int(credit.position),
                credit=credit.credit,
                source=credit.source,
            )
            for credit, name in rows
        ],
    )


@router.get("/creators/capabilities", response_model=CreatorCapabilitiesOut)
async def get_creator_capabilities() -> CreatorCapabilitiesOut:
    return CreatorCapabilitiesOut(
        groups=[
            CreditRoleGroupOut(
                key=group.key, label=group.label, roles=list(roles_in_group(group.key))
            )
            for group in ROLE_GROUPS
        ],
        roles=[
            CreditRoleOut(key=role.key, label=role.label, group=role.group)
            for role in CREDIT_ROLES
        ],
        types=[
            TypeCreditCapabilityOut(
                type=profile.type.value,
                label=profile.label,
                credit_groups=sorted(
                    profile.credit_groups,
                    key=lambda key: _GROUP_ORDER.get(key, 999),
                ),
                default_credit_role=profile.default_credit_role,
                roles=list(roles_for_type(profile.type.value)),
            )
            for profile in TYPE_PROFILES
            if profile.enabled
        ],
    )


@router.get("/creators", response_model=CreatorList)
async def list_creators(
    q: str | None = Query(default=None, max_length=200),
    group: str | None = Query(default=None, max_length=40),
    role: str | None = Query(default=None, max_length=40),
    type_: ResourceType | None = Query(default=None, alias="type"),
    limit: int = Query(default=50, ge=1, le=_MAX_PAGE),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> CreatorList:
    roles = _resolve_roles(group, role)
    type_value = type_.value if type_ is not None else None
    if roles is not None and len(roles) == 0:
        return CreatorList(items=[], total=0, limit=limit, offset=offset)
    assert roles is not None
    filtered = bool(group or role or type_value)
    conditions = []
    if filtered:
        conditions.append(_visible_credit_exists(CreatorRow.id, roles, type_value))
    else:
        conditions.append(
            or_(
                _visible_credit_exists(CreatorRow.id, _ALL_ROLES, None),
                ~_any_credit_exists(CreatorRow.id),
            )
        )
    clean = (q or "").strip()
    if clean:
        conditions.append(
            or_(
                CreatorRow.name.contains(clean),
                CreatorRow.sort_name.contains(clean),
                func.lower(func.coalesce(CreatorRow.mbid, "")).contains(clean.casefold()),
            )
        )
    total = int(
        (
            await session.execute(
                select(func.count(CreatorRow.id)).where(*conditions)
            )
        ).scalar_one()
    )
    creators = (
        await session.execute(
            select(CreatorRow)
            .where(*conditions)
            .order_by(func.lower(CreatorRow.name), CreatorRow.id)
            .limit(limit)
            .offset(offset)
        )
    ).scalars().all()
    ids = [int(item.id) for item in creators]
    counts, role_map = await _aggregate(session, ids, roles, type_value)
    return CreatorList(
        items=[_to_summary(item, counts, role_map) for item in creators],
        total=total,
        limit=limit,
        offset=offset,
    )


async def _creator_detail(session: AsyncSession, creator: CreatorRow) -> CreatorDetail:
    has_any = bool(
        await session.scalar(
            select(_any_credit_exists(creator.id).label("has"))
        )
    )
    counts, role_map = await _aggregate(session, [int(creator.id)], _ALL_ROLES, None)
    visible_count = counts.get(int(creator.id), (0, 0))[0]
    if has_any and visible_count == 0:
        raise HTTPException(status_code=404, detail="creator not found")
    rows = (
        await session.execute(
            apply_privacy(
                select(
                    ResourceRow.id,
                    ResourceRow.title,
                    ResourceRow.type,
                    ResourceCreditRow.role,
                    ResourceCreditRow.credit,
                    ResourceCreditRow.position,
                )
                .join(ResourceCreditRow, ResourceCreditRow.resource_id == ResourceRow.id)
                .where(
                    ResourceCreditRow.creator_id == creator.id,
                    ResourceRow.status == "active",
                )
                .order_by(
                    ResourceRow.type,
                    ResourceRow.title,
                    ResourceRow.id,
                    ResourceCreditRow.position,
                    ResourceCreditRow.role,
                )
            )
        )
    ).all()
    items: list[CreatorCreditItem] = []
    groups: dict[str, list[CreatorCreditItem]] = {}
    for resource_id, title, type_value, role, credit, position in rows:
        item = CreatorCreditItem(
            id=int(resource_id),
            title=title,
            type=type_value,
            role=role,
            credit=credit,
            position=int(position or 0),
        )
        items.append(item)
        groups.setdefault(type_value, []).append(item)
    summary = _to_summary(creator, counts, role_map)
    return CreatorDetail(
        **summary.model_dump(),
        groups=[
            CreatorCreditGroup(type=type_value, items=group_items)
            for type_value, group_items in groups.items()
        ],
        resources=items,
    )


@router.get("/creators/{creator_id}", response_model=CreatorDetail)
async def get_creator(
    creator_id: int,
    session: AsyncSession = Depends(get_session),
) -> CreatorDetail:
    creator = await session.get(CreatorRow, creator_id)
    if creator is None:
        raise HTTPException(status_code=404, detail="creator not found")
    return await _creator_detail(session, creator)


@router.post("/creators", response_model=CreatorDetail)
async def create_creator(
    body: CreatorCreate,
    session: AsyncSession = Depends(get_session),
) -> CreatorDetail:
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="name required")
    mbid = (body.mbid or "").strip().casefold() or None
    if mbid and await find_creator_by_mbid(session, mbid) is not None:
        raise HTTPException(status_code=409, detail="mbid already exists")
    now = db_now()
    creator = CreatorRow(
        kind=body.kind,
        name=name,
        sort_name=(body.sort_name or "").strip() or None,
        mbid=mbid,
        bio=body.bio.strip(),
        avatar_url=body.avatar_url.strip(),
        links=links_json(body.links),
        source=(body.source or "manual").strip() or "manual",
        created_at=now,
        updated_at=now,
    )
    session.add(creator)
    await session.commit()
    await session.refresh(creator)
    return await _creator_detail(session, creator)


@router.patch("/creators/{creator_id}", response_model=CreatorDetail)
async def update_creator(
    creator_id: int,
    body: CreatorUpdate,
    session: AsyncSession = Depends(get_session),
) -> CreatorDetail:
    creator = await session.get(CreatorRow, creator_id)
    if creator is None:
        raise HTTPException(status_code=404, detail="creator not found")
    values = body.model_dump(exclude_unset=True)
    old_name = creator.name
    if "name" in values:
        name = str(values["name"] or "").strip()
        if not name:
            raise HTTPException(status_code=422, detail="name required")
        creator.name = name
    if "kind" in values and values["kind"] is not None:
        creator.kind = values["kind"]
    if "sort_name" in values:
        raw = values["sort_name"]
        creator.sort_name = str(raw).strip() if raw and str(raw).strip() else None
    if "mbid" in values:
        mbid = str(values["mbid"] or "").strip().casefold() or None
        if mbid:
            existing = await find_creator_by_mbid(session, mbid)
            if existing is not None and int(existing.id) != creator_id:
                raise HTTPException(status_code=409, detail="mbid already exists")
        creator.mbid = mbid
    if "bio" in values:
        creator.bio = str(values["bio"] or "").strip()
    if "avatar_url" in values:
        creator.avatar_url = str(values["avatar_url"] or "").strip()
    if "links" in values:
        creator.links = links_json(values["links"] or [])
    creator.updated_at = db_now()
    if creator.name != old_name:
        # 兼容 adapter 的展示名跟随 creator 改名；不触碰显式 credit 文本。
        await session.execute(
            update(AudioArtistRow)
            .where(AudioArtistRow.creator_id == creator_id)
            .values(name=creator.name, updated_at=creator.updated_at)
        )
        await session.execute(
            update(PersonRow)
            .where(PersonRow.creator_id == creator_id)
            .values(name=creator.name, updated_at=creator.updated_at)
        )
    await session.commit()
    await session.refresh(creator)
    return await _creator_detail(session, creator)


@router.delete("/creators/{creator_id}", status_code=204)
async def delete_creator(
    creator_id: int,
    session: AsyncSession = Depends(get_session),
) -> None:
    creator = await session.get(CreatorRow, creator_id)
    if creator is None:
        raise HTTPException(status_code=404, detail="creator not found")
    await session.delete(creator)
    await session.commit()


@router.post("/creators/{creator_id}/merge", response_model=CreatorDetail)
async def merge_creator(
    creator_id: int,
    body: CreatorMergeRequest,
    session: AsyncSession = Depends(get_session),
) -> CreatorDetail:
    if creator_id == body.source_id:
        raise HTTPException(status_code=422, detail="cannot merge into itself")
    target = await merge_creators(session, creator_id, body.source_id)
    if target is None:
        raise HTTPException(status_code=404, detail="creator not found")
    await session.commit()
    await session.refresh(target)
    return await _creator_detail(session, target)


@router.get("/resources/{resource_id}/credits", response_model=ResourceCreditsOut)
async def get_resource_credits(
    resource_id: int,
    session: AsyncSession = Depends(get_session),
) -> ResourceCreditsOut:
    return await _credits_out(session, resource_id)


@router.put("/resources/{resource_id}/credits", response_model=ResourceCreditsOut)
async def put_resource_credits(
    resource_id: int,
    body: ResourceCreditsPut,
    session: AsyncSession = Depends(get_session),
) -> ResourceCreditsOut:
    resource = await session.get(ResourceRow, resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="resource not found")
    allowed = set(roles_for_type(resource.type))
    seen: set[tuple[int, str]] = set()
    prepared: list[dict] = []
    for item in body.credits:
        if item.role not in allowed:
            raise HTTPException(
                status_code=422,
                detail=f"role {item.role} is not allowed for type {resource.type}",
            )
        key = (int(item.creator_id), item.role)
        if key in seen:
            raise HTTPException(status_code=422, detail="duplicate creator and role")
        seen.add(key)
        creator = await session.get(CreatorRow, item.creator_id)
        if creator is None:
            raise HTTPException(status_code=422, detail="creator not found")
        if resource.type == "audio" and group_of_role(item.role) == "music":
            await ensure_audio_artist_for_creator(session, creator)
        prepared.append(
            {
                "creator_id": int(item.creator_id),
                "role": item.role,
                "position": int(item.position),
                "credit": (item.credit or "").strip() or None,
            }
        )
    await replace_resource_credits(session, resource_id, prepared, source="manual")
    await session.commit()
    return await _credits_out(session, resource_id)
