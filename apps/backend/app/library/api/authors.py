"""作者聚合与作者资料。

列表/详情只读取 resources.author；资料（简介、头像、链接）单独存
author_profiles，避免把展示字段写进资源表。
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.domain.models import ResourceType
from app.library.infrastructure.orm import ResourceRow
from app.library.infrastructure.resource_query import apply_privacy
from app.shared.db.db import get_session

router = APIRouter(tags=["library-authors"])


class AuthorProfileUpdate(BaseModel):
    bio: str = Field(default="", max_length=4000)
    avatar_url: str = Field(default="", max_length=1000)
    links: list[str] = Field(default_factory=list, max_length=20)


def _profile_payload(name: str, row: dict | None) -> dict:
    links: list[str] = []
    if row:
        try:
            raw = json.loads(row.get("links") or "[]")
            if isinstance(raw, list):
                links = [str(item) for item in raw if str(item).strip()]
        except (TypeError, ValueError):
            links = []
    return {
        "name": name,
        "bio": (row or {}).get("bio") or "",
        "avatarUrl": (row or {}).get("avatar_url") or "",
        "links": links,
        "updatedAt": (row or {}).get("updated_at"),
    }


@router.get("/authors")
async def list_authors(
    q: str | None = None,
    type_: ResourceType | None = Query(default=None, alias="type"),
    session: AsyncSession = Depends(get_session),
):
    """按 author 分组，返回作品数与类型数；q 为包含匹配。"""
    stmt = (
        select(ResourceRow.author, func.count(ResourceRow.id), func.count(func.distinct(ResourceRow.type)))
        .where(ResourceRow.status == "active", ResourceRow.author.is_not(None), ResourceRow.author != "")
        .group_by(ResourceRow.author)
        .order_by(func.count(ResourceRow.id).desc(), ResourceRow.author)
        .limit(500)
    )
    stmt = apply_privacy(stmt)
    if type_ is not None:
        stmt = stmt.where(ResourceRow.type == type_.value)
    if q and q.strip():
        stmt = stmt.where(ResourceRow.author.contains(q.strip()))
    rows = (await session.execute(stmt)).all()
    return {
        "authors": [
            {"name": name, "count": count, "typeCount": type_count}
            for name, count, type_count in rows
        ]
    }


@router.get("/authors/{name}")
async def get_author(
    name: str,
    session: AsyncSession = Depends(get_session),
):
    """作者详情：该作者的 active 作品，按类型分组。"""
    stmt = (
        select(ResourceRow.id, ResourceRow.title, ResourceRow.type)
        .where(
            ResourceRow.status == "active",
            ResourceRow.author == name,
        )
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
        "name": name,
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
    row = (
        await session.execute(
            text(
                "SELECT name, bio, avatar_url, links, updated_at "
                "FROM author_profiles WHERE name = :name"
            ),
            {"name": name},
        )
    ).mappings().first()
    return _profile_payload(name, dict(row) if row else None)


@router.put("/authors/{name}/profile")
async def save_author_profile(
    name: str,
    body: AuthorProfileUpdate,
    session: AsyncSession = Depends(get_session),
):
    clean_name = name.strip()
    if not clean_name:
        raise HTTPException(status_code=404, detail="author not found")
    updated_at = datetime.now(UTC).isoformat()
    links = [item.strip() for item in body.links if item.strip()][:20]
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
            "bio": body.bio.strip(),
            "avatar_url": body.avatar_url.strip(),
            "links": json.dumps(links, ensure_ascii=False),
            "updated_at": updated_at,
        },
    )
    await session.commit()
    row = (
        await session.execute(
            text(
                "SELECT name, bio, avatar_url, links, updated_at "
                "FROM author_profiles WHERE name = :name"
            ),
            {"name": clean_name},
        )
    ).mappings().first()
    return _profile_payload(clean_name, dict(row) if row else None)
