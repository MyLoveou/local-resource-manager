"""作者聚合与作者资料（由通用 creators + resource_credits 驱动）。

`/library/authors*` 是兼容 adapter：对外保持按名字访问的形状，但数据来自
authorship 角色组的署名；类型范围来自 type_profile 的角色组能力，不再读
resources.author（那只是兼容镜像列）或按类型写死排除。
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.domain.credits import roles_in_group
from app.library.domain.models import ResourceType
from app.library.domain.type_profile import types_supporting_group
from app.library.infrastructure.orm import (
    CreatorRow,
    ResourceCreditRow,
    ResourceRow,
)
from app.library.infrastructure.resource_query import apply_privacy
from app.shared.db.db import get_session
from app.shared.utils.time import db_now

router = APIRouter(tags=["library-authors"])

_AUTHORSHIP_ROLES = roles_in_group("authorship")
_AUTHORSHIP_TYPES = tuple(t.value for t in types_supporting_group("authorship"))


class AuthorProfileUpdate(BaseModel):
    bio: str = Field(default="", max_length=4000)
    avatar_url: str = Field(default="", max_length=1000)
    links: list[str] = Field(default_factory=list, max_length=20)


def _parse_links(raw: str | None) -> list[str]:
    try:
        data = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [str(item).strip() for item in data if str(item).strip()][:20]


def _links_json(links: list[str]) -> str:
    cleaned = [str(item).strip() for item in links if str(item).strip()][:20]
    return json.dumps(cleaned, ensure_ascii=False)


async def _resolve_author_creator(
    session: AsyncSession, name: str
) -> CreatorRow:
    rows = (
        await session.execute(
            select(CreatorRow)
            .where(CreatorRow.name == name, CreatorRow.source == "author")
            .order_by(CreatorRow.id)
            .limit(2)
        )
    ).scalars().all()
    if len(rows) == 1:
        return rows[0]
    now = db_now()
    creator = CreatorRow(
        kind="person",
        name=name,
        source="author",
        created_at=now,
        updated_at=now,
    )
    session.add(creator)
    await session.flush()
    return creator


def _profile_payload(name: str, row: CreatorRow | None, updated_at: str | None = None) -> dict:
    if row is None:
        return {
            "name": name,
            "bio": "",
            "avatarUrl": "",
            "links": [],
            "updatedAt": None,
        }
    links = _parse_links(row.links)
    stamp = updated_at
    if stamp is None and (row.bio or row.avatar_url or links):
        stamp = row.updated_at
    return {
        "name": name,
        "bio": row.bio or "",
        "avatarUrl": row.avatar_url or "",
        "links": links,
        "updatedAt": stamp,
    }


def _authorship_stmt():
    return (
        select(
            CreatorRow.id,
            CreatorRow.name,
            func.count(func.distinct(ResourceRow.id)),
            func.count(func.distinct(ResourceRow.type)),
        )
        .join(ResourceCreditRow, ResourceCreditRow.creator_id == CreatorRow.id)
        .join(ResourceRow, ResourceRow.id == ResourceCreditRow.resource_id)
        .where(
            ResourceRow.status == "active",
            ResourceRow.type.in_(_AUTHORSHIP_TYPES),
            ResourceCreditRow.role.in_(_AUTHORSHIP_ROLES),
        )
    )


async def _canonical_creator(
    session: AsyncSession, name: str, *, create: bool = False
) -> CreatorRow | None:
    """按名字找作者 creator：优先有可见作者作品者，其次同来源 profile-only。

    同名 creator 可能有多个（显式创建）；这里只挑一个做旧名字路由的确定性
    adapter，绝不被用于合并。
    """

    stmt = (
        _authorship_stmt()
        .where(CreatorRow.name == name)
        .group_by(CreatorRow.id, CreatorRow.name)
        .order_by(func.count(func.distinct(ResourceRow.id)).desc(), CreatorRow.id)
        .limit(1)
    )
    stmt = apply_privacy(stmt)
    row = (await session.execute(stmt)).first()
    if row is not None:
        return await session.get(CreatorRow, int(row[0]))
    fallback = (
        await session.execute(
            select(CreatorRow)
            .where(CreatorRow.name == name, CreatorRow.source == "author")
            .order_by(CreatorRow.id)
            .limit(1)
        )
    ).scalars().first()
    if fallback is not None:
        return fallback
    if not create:
        return None
    return await _resolve_author_creator(session, name)


@router.get("/authors")
async def list_authors(
    q: str | None = None,
    type_: ResourceType | None = Query(default=None, alias="type"),
    session: AsyncSession = Depends(get_session),
):
    """按作者 creator 分组，返回作品数与类型数；q 为包含匹配。"""
    if type_ is not None and type_.value not in _AUTHORSHIP_TYPES:
        return {"authors": []}
    stmt = _authorship_stmt()
    if type_ is not None:
        stmt = stmt.where(ResourceRow.type == type_.value)
    if q and q.strip():
        stmt = stmt.where(CreatorRow.name.contains(q.strip()))
    stmt = apply_privacy(stmt)
    stmt = (
        stmt.group_by(CreatorRow.id, CreatorRow.name)
        .order_by(
            func.count(func.distinct(ResourceRow.id)).desc(),
            CreatorRow.name,
            CreatorRow.id,
        )
        .limit(500)
    )
    rows = (await session.execute(stmt)).all()
    return {
        "authors": [
            {
                "creatorId": int(creator_id),
                "name": name,
                "count": int(count),
                "typeCount": int(type_count),
            }
            for creator_id, name, count, type_count in rows
        ]
    }


@router.get("/authors/{name}")
async def get_author(
    name: str,
    session: AsyncSession = Depends(get_session),
):
    """作者详情：该 creator 的 active 作者作品（authorship 角色组），按类型分组。"""
    creator = await _canonical_creator(session, name)
    if creator is None:
        raise HTTPException(status_code=404, detail="author not found")
    stmt = (
        select(ResourceRow.id, ResourceRow.title, ResourceRow.type)
        .join(ResourceCreditRow, ResourceCreditRow.resource_id == ResourceRow.id)
        .where(
            ResourceRow.status == "active",
            ResourceCreditRow.creator_id == creator.id,
            ResourceCreditRow.role.in_(_AUTHORSHIP_ROLES),
            ResourceRow.type.in_(_AUTHORSHIP_TYPES),
        )
        .group_by(ResourceRow.id, ResourceRow.title, ResourceRow.type)
        .order_by(ResourceRow.type, ResourceRow.title, ResourceRow.id)
    )
    stmt = apply_privacy(stmt)
    rows = (await session.execute(stmt)).all()
    if not rows:
        raise HTTPException(status_code=404, detail="author not found")
    groups: dict[str, list[dict]] = {}
    for resource_id, title, type_ in rows:
        groups.setdefault(type_, []).append({"id": resource_id, "title": title, "type": type_})
    return {
        "creatorId": int(creator.id),
        "name": creator.name,
        "count": len(rows),
        "typeCount": len(groups),
        "groups": [
            {"type": type_, "items": items}
            for type_, items in groups.items()
        ],
    }


@router.get("/authors/{name}/profile")
async def get_author_profile(
    name: str,
    session: AsyncSession = Depends(get_session),
):
    creator = await _canonical_creator(session, name)
    return _profile_payload(name, creator)


@router.put("/authors/{name}/profile")
async def save_author_profile(
    name: str,
    body: AuthorProfileUpdate,
    session: AsyncSession = Depends(get_session),
):
    clean_name = name.strip()
    if not clean_name:
        raise HTTPException(status_code=404, detail="author not found")
    creator = await _canonical_creator(session, clean_name, create=True)
    assert creator is not None
    updated_at = datetime.now(UTC).isoformat()
    links = [item.strip() for item in body.links if item.strip()][:20]
    creator.bio = body.bio.strip()
    creator.avatar_url = body.avatar_url.strip()
    creator.links = _links_json(links)
    creator.updated_at = updated_at
    # 兼容镜像：旧表仍可读，但接口真源是 creators。
    await session.execute(
        text(
            "INSERT INTO author_profiles (name, bio, avatar_url, links, updated_at) "
            "VALUES (:name, :bio, :avatar_url, :links, :updated_at) "
            "ON CONFLICT(name) DO UPDATE SET "
            "bio = excluded.bio, avatar_url = excluded.avatar_url, "
            "links = excluded.links, updated_at = excluded.updated_at"
        ),
        {
            "name": clean_name,
            "bio": creator.bio,
            "avatar_url": creator.avatar_url,
            "links": json.dumps(links, ensure_ascii=False),
            "updated_at": updated_at,
        },
    )
    await session.commit()
    return _profile_payload(clean_name, creator, updated_at)
