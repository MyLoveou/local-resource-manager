""" creators / resource_credits 的统一读写辅助。

运行时所有写入路径（资源保存、作者、人物关联、音频导入/MB 确认）都经过这里，
同步维护旧列/旧关联表作为兼容镜像；真源始终是 resource_credits。
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.domain.credits import is_known_role, split_credit_names
from app.library.domain.models import ResourceType
from app.library.domain.type_profile import default_credit_role
from app.library.infrastructure.orm import (
    CreatorRow,
    PersonRow,
    ResourceCreditRow,
    ResourcePersonRow,
    ResourceRow,
)
from app.library.infrastructure.orm_audio import AudioArtistRow
from app.shared.utils.time import db_now

SOURCE_AUTHOR = "author"
SOURCE_AUDIO = "audio"
SOURCE_PERSON = "person"
SOURCE_MANUAL = "manual"
# 旧 resources.author 列派生出来的署名；改作者时整组替换。
AUTHOR_FIELD_SOURCES = ("author_field", "legacy_author")

_MARK_PERSON = "person_creator"


async def mark_backfill(session: AsyncSession, scope: str, key: str) -> None:
    await session.execute(
        text(
            "INSERT OR IGNORE INTO creator_backfill_marks (scope, key) "
            "VALUES (:scope, :key)"
        ),
        {"scope": scope, "key": str(key)},
    )


def parse_links(raw: str | None) -> list[str]:
    try:
        data = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [str(item).strip() for item in data if str(item).strip()][:20]


def links_json(links: list[str] | None) -> str:
    cleaned = [str(item).strip() for item in (links or []) if str(item).strip()][:20]
    return json.dumps(cleaned, ensure_ascii=False)


async def find_creator_by_mbid(session: AsyncSession, mbid: str | None) -> CreatorRow | None:
    clean = (mbid or "").strip().casefold()
    if not clean:
        return None
    return (
        await session.execute(
            select(CreatorRow)
            .where(func.lower(CreatorRow.mbid) == clean)
            .order_by(CreatorRow.id)
            .limit(1)
        )
    ).scalars().first()


async def resolve_author_creator(session: AsyncSession, name: str) -> CreatorRow:
    """作者字段/旧作者来源：只在 author 来源里复用唯一同名 creator，不跨来源合并。"""

    clean = (name or "").strip()
    if not clean:
        raise ValueError("creator name required")
    rows = (
        await session.execute(
            select(CreatorRow)
            .where(CreatorRow.name == clean, CreatorRow.source == SOURCE_AUTHOR)
            .order_by(CreatorRow.id)
            .limit(2)
        )
    ).scalars().all()
    if len(rows) == 1:
        return rows[0]
    now = db_now()
    creator = CreatorRow(
        kind="person",
        name=clean,
        source=SOURCE_AUTHOR,
        created_at=now,
        updated_at=now,
    )
    session.add(creator)
    await session.flush()
    return creator


async def ensure_creator_for_person(session: AsyncSession, person: PersonRow) -> CreatorRow:
    if person.creator_id is not None:
        creator = await session.get(CreatorRow, person.creator_id)
        if creator is not None:
            await mark_backfill(session, _MARK_PERSON, str(person.id))
            return creator
    now = db_now()
    creator = CreatorRow(
        kind="person",
        name=person.name,
        bio=person.description or "",
        source=SOURCE_PERSON,
        created_at=now,
        updated_at=now,
    )
    session.add(creator)
    await session.flush()
    person.creator_id = creator.id
    await session.flush()
    await mark_backfill(session, _MARK_PERSON, str(person.id))
    return creator


async def insert_credit(
    session: AsyncSession,
    resource_id: int,
    creator_id: int,
    role: str,
    *,
    position: int = 0,
    credit: str | None = None,
    source: str = SOURCE_MANUAL,
    replace_existing: bool = True,
) -> None:
    if not is_known_role(role):
        raise ValueError(f"unknown credit role: {role}")
    values = {
        "resource_id": resource_id,
        "creator_id": creator_id,
        "role": role,
        "position": position,
        "credit": credit,
        "source": source,
    }
    stmt = sqlite_insert(ResourceCreditRow).values(**values)
    keys = ["resource_id", "creator_id", "role"]
    if replace_existing:
        stmt = stmt.on_conflict_do_update(
            index_elements=keys,
            set_={
                "position": position,
                "credit": credit,
                "source": source,
            },
        )
    else:
        stmt = stmt.on_conflict_do_nothing(index_elements=keys)
    await session.execute(stmt)


async def sync_author_field_credit(
    session: AsyncSession,
    resource_id: int,
    type_: ResourceType | str,
    author: str | None,
) -> None:
    """把旧 author 字段同步进 resource_credits（source=author_field）。

    只在作者/类型变更时调用；先清掉之前由字段派生的署名，再按类型默认角色写入。
    """

    await session.execute(
        delete(ResourceCreditRow).where(
            ResourceCreditRow.resource_id == resource_id,
            ResourceCreditRow.source.in_(AUTHOR_FIELD_SOURCES),
        )
    )
    raw = (author or "").strip()
    role = default_credit_role(type_)
    if not raw or role is None:
        return
    is_audio = (type_.value if isinstance(type_, ResourceType) else str(type_)) == "audio"
    names = split_credit_names(raw) if is_audio else [raw]
    for position, name in enumerate(names):
        if is_audio:
            from app.library.infrastructure.creator_audio_store import (
                ensure_audio_artist_for_name,
                ensure_creator_for_audio_artist,
            )

            artist = await ensure_audio_artist_for_name(session, name)
            creator = await ensure_creator_for_audio_artist(session, artist)
        else:
            creator = await resolve_author_creator(session, name)
        await insert_credit(
            session,
            resource_id,
            creator.id,
            role,
            position=position,
            credit=name,
            source="author_field",
            replace_existing=False,
        )


async def sync_person_credits(
    session: AsyncSession, resource_ids: list[int]
) -> None:
    """按 resource_persons 重算 performer credits（source=person）。"""

    ids = list(dict.fromkeys(int(item) for item in resource_ids))
    if not ids:
        return
    await session.execute(
        delete(ResourceCreditRow).where(
            ResourceCreditRow.resource_id.in_(ids),
            ResourceCreditRow.source == "person",
            ResourceCreditRow.role == "performer",
        )
    )
    rows = (
        await session.execute(
            select(ResourcePersonRow, PersonRow)
            .join(PersonRow, PersonRow.id == ResourcePersonRow.person_id)
            .where(ResourcePersonRow.resource_id.in_(ids))
            .order_by(PersonRow.name, PersonRow.id)
        )
    ).all()
    positions: dict[int, int] = {}
    for link, person in rows:
        creator = await ensure_creator_for_person(session, person)
        position = positions.get(int(link.resource_id), 0)
        positions[int(link.resource_id)] = position + 1
        await insert_credit(
            session,
            int(link.resource_id),
            creator.id,
            "performer",
            position=position,
            credit=person.name,
            source="person",
            replace_existing=False,
        )


async def replace_resource_credits(
    session: AsyncSession,
    resource_id: int,
    credits: list[dict[str, Any]],
    *,
    source: str = SOURCE_MANUAL,
) -> None:
    """整表替换某资源的署名（统一 API），并回写旧 resources.author 镜像。"""

    await session.execute(
        delete(ResourceCreditRow).where(ResourceCreditRow.resource_id == resource_id)
    )
    for item in credits:
        await insert_credit(
            session,
            resource_id,
            int(item["creator_id"]),
            str(item["role"]),
            position=int(item.get("position") or 0),
            credit=item.get("credit"),
            source=source,
            replace_existing=True,
        )
    await session.flush()
    resource = await session.get(ResourceRow, resource_id)
    if resource is None:
        return
    role = default_credit_role(resource.type)
    rows = (
        await session.execute(
            select(ResourceCreditRow, CreatorRow)
            .join(CreatorRow, CreatorRow.id == ResourceCreditRow.creator_id)
            .where(ResourceCreditRow.resource_id == resource_id)
            .order_by(ResourceCreditRow.position, ResourceCreditRow.creator_id)
        )
    ).all()
    primary = next((row for row in rows if row[0].role == role), None)
    if primary is None:
        primary = next((row for row in rows if row[0].role in ("author", "artist")), None)
    resource.author = (
        (primary[0].credit or primary[1].name).strip() if primary is not None else None
    )
    resource.updated_at = db_now()


async def merge_creators(
    session: AsyncSession, target_id: int, source_id: int
) -> CreatorRow | None:
    """显式合并：把 source 的署名/资料/关联搬到 target，绝不按名字自动做。"""

    if target_id == source_id:
        return await session.get(CreatorRow, target_id)
    target = await session.get(CreatorRow, target_id)
    source = await session.get(CreatorRow, source_id)
    if target is None or source is None:
        return None
    target_keys = set(
        (
            await session.execute(
                select(ResourceCreditRow.resource_id, ResourceCreditRow.role).where(
                    ResourceCreditRow.creator_id == target_id
                )
            )
        ).all()
    )
    source_credits = (
        await session.execute(
            select(ResourceCreditRow).where(ResourceCreditRow.creator_id == source_id)
        )
    ).scalars().all()
    for credit in source_credits:
        if (credit.resource_id, credit.role) in target_keys:
            await session.delete(credit)
            continue
        credit.creator_id = target_id
        target_keys.add((credit.resource_id, credit.role))
    await session.execute(
        update(AudioArtistRow)
        .where(AudioArtistRow.creator_id == source_id)
        .values(creator_id=target_id)
    )
    await session.execute(
        update(PersonRow)
        .where(PersonRow.creator_id == source_id)
        .values(creator_id=target_id)
    )
    if not target.bio and source.bio:
        target.bio = source.bio
    if not target.avatar_url and source.avatar_url:
        target.avatar_url = source.avatar_url
    merged_links = list(dict.fromkeys([*parse_links(target.links), *parse_links(source.links)]))
    target.links = links_json(merged_links)
    if not target.sort_name and source.sort_name:
        target.sort_name = source.sort_name
    if not target.mbid and source.mbid:
        mbid = source.mbid
        # ux_creators_mbid 是唯一索引：先把 source 清空并落库，再赋给 target。
        source.mbid = None
        await session.flush()
        target.mbid = mbid
    target.updated_at = db_now()
    await session.flush()
    await session.delete(source)
    await session.flush()
    return target
