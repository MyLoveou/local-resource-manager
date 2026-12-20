"""通用 creator / resource_credits 的仓储（SQL/ORM 查询与写入都留在这里）。"""

from __future__ import annotations

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.creator_schemas import (
    CreatorCreate,
    CreatorCreditGroup,
    CreatorCreditItem,
    CreatorDetail,
    CreatorList,
    CreatorRoleCount,
    CreatorUpdate,
    ResourceCreditOut,
    ResourceCreditsOut,
    ResourceCreditsPut,
)
from app.library.domain.credits import group_of_role
from app.library.domain.type_profile import roles_for_type
from app.library.infrastructure.creator_audio_store import ensure_audio_artist_for_creator
from app.library.infrastructure.creator_queries import (
    ALL_ROLES,
    aggregate_credit_stats,
    any_credit_exists,
    summary_from_stats,
    visible_credit_exists,
)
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
from app.shared.utils.time import db_now


class CreatorRepository:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def list_creators(
        self,
        *,
        q: str | None,
        roles: tuple[str, ...],
        filtered: bool,
        type_value: str | None,
        limit: int,
        offset: int,
    ) -> CreatorList:
        conditions = []
        if filtered:
            conditions.append(visible_credit_exists(CreatorRow.id, roles, type_value))
        else:
            conditions.append(
                or_(
                    visible_credit_exists(CreatorRow.id, ALL_ROLES, None),
                    ~any_credit_exists(CreatorRow.id),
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
                await self._session.execute(
                    select(func.count(CreatorRow.id)).where(*conditions)
                )
            ).scalar_one()
        )
        creators = (
            await self._session.execute(
                select(CreatorRow)
                .where(*conditions)
                .order_by(func.lower(CreatorRow.name), CreatorRow.id)
                .limit(limit)
                .offset(offset)
            )
        ).scalars().all()
        ids = [int(item.id) for item in creators]
        counts, role_map = await aggregate_credit_stats(
            self._session, ids, roles, type_value
        )
        return CreatorList(
            items=[summary_from_stats(item, counts, role_map) for item in creators],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def _creator_detail(self, creator: CreatorRow) -> CreatorDetail:
        session = self._session
        has_any = bool(
            await session.scalar(select(any_credit_exists(creator.id).label("has")))
        )
        counts, role_map = await aggregate_credit_stats(
            session, [int(creator.id)], ALL_ROLES, None
        )
        visible_count = counts.get(int(creator.id), (0, 0))[0]
        if has_any and visible_count == 0:
            raise LookupError("creator not found")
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
        summary = summary_from_stats(creator, counts, role_map)
        return CreatorDetail(
            **summary.model_dump(),
            groups=[
                CreatorCreditGroup(type=type_value, items=group_items)
                for type_value, group_items in groups.items()
            ],
            resources=items,
        )

    async def get_creator(self, creator_id: int) -> CreatorDetail:
        creator = await self._session.get(CreatorRow, creator_id)
        if creator is None:
            raise LookupError("creator not found")
        return await self._creator_detail(creator)

    async def create_creator(self, body: CreatorCreate) -> CreatorDetail:
        name = body.name.strip()
        if not name:
            raise ValueError("name required")
        mbid = (body.mbid or "").strip().casefold() or None
        if mbid and await find_creator_by_mbid(self._session, mbid) is not None:
            raise FileExistsError("mbid already exists")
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
        self._session.add(creator)
        await self._session.commit()
        await self._session.refresh(creator)
        return await self._creator_detail(creator)

    async def update_creator(
        self, creator_id: int, body: CreatorUpdate
    ) -> CreatorDetail:
        session = self._session
        creator = await session.get(CreatorRow, creator_id)
        if creator is None:
            raise LookupError("creator not found")
        values = body.model_dump(exclude_unset=True)
        old_name = creator.name
        if "name" in values:
            name = str(values["name"] or "").strip()
            if not name:
                raise ValueError("name required")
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
                    raise FileExistsError("mbid already exists")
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
        return await self._creator_detail(creator)

    async def delete_creator(self, creator_id: int) -> None:
        creator = await self._session.get(CreatorRow, creator_id)
        if creator is None:
            raise LookupError("creator not found")
        await self._session.delete(creator)
        await self._session.commit()

    async def merge_creator(self, creator_id: int, source_id: int) -> CreatorDetail:
        if creator_id == source_id:
            raise ValueError("cannot merge into itself")
        target = await merge_creators(self._session, creator_id, source_id)
        if target is None:
            raise LookupError("creator not found")
        await self._session.commit()
        await self._session.refresh(target)
        return await self._creator_detail(target)

    async def _credits_out(self, resource_id: int) -> ResourceCreditsOut:
        session = self._session
        resource = await session.get(ResourceRow, resource_id)
        if resource is None:
            raise LookupError("resource not found")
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

    async def get_resource_credits(self, resource_id: int) -> ResourceCreditsOut:
        return await self._credits_out(resource_id)

    async def put_resource_credits(
        self, resource_id: int, body: ResourceCreditsPut
    ) -> ResourceCreditsOut:
        session = self._session
        resource = await session.get(ResourceRow, resource_id)
        if resource is None:
            raise LookupError("resource not found")
        allowed = set(roles_for_type(resource.type))
        seen: set[tuple[int, str]] = set()
        prepared: list[dict] = []
        for item in body.credits:
            if item.role not in allowed:
                raise ValueError(
                    f"role {item.role} is not allowed for type {resource.type}"
                )
            key = (int(item.creator_id), item.role)
            if key in seen:
                raise ValueError("duplicate creator and role")
            seen.add(key)
            creator = await session.get(CreatorRow, item.creator_id)
            if creator is None:
                raise ValueError("creator not found")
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
        return await self._credits_out(resource_id)


__all__ = ["CreatorRepository"]
