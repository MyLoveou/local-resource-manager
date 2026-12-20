"""扮演者/人物资料：读写 creators，并兼容镜像到旧 person_profiles 表。

新真源是 creators.bio / avatar_url / links；旧表保留给旧代码/旧数据读取，
不再作为接口的真源。
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.infrastructure.creator_store import (
    ensure_creator_for_person,
    links_json,
    parse_links,
)
from app.library.infrastructure.orm import CreatorRow, PersonRow
from app.shared.db.db import get_session

router = APIRouter(prefix="/persons", tags=["library-persons"])


class PersonProfileUpdate(BaseModel):
    bio: str = Field(default="", max_length=4000)
    avatar_url: str = Field(default="", max_length=1000)
    links: list[str] = Field(default_factory=list, max_length=20)


def _profile_payload(person_id: int, creator: CreatorRow, updated_at: str | None) -> dict:
    return {
        "personId": person_id,
        "bio": creator.bio or "",
        "avatarUrl": creator.avatar_url or "",
        "links": parse_links(creator.links),
        "updatedAt": updated_at,
    }


def _profile_updated_at(creator: CreatorRow) -> str | None:
    if not (creator.bio or creator.avatar_url or parse_links(creator.links)):
        return None
    return creator.updated_at


async def _require_person(session: AsyncSession, person_id: int) -> PersonRow:
    person = await session.get(PersonRow, person_id)
    if person is None:
        raise HTTPException(status_code=404, detail="person not found")
    return person


@router.get("/{person_id}/profile")
async def get_person_profile(
    person_id: int,
    session: AsyncSession = Depends(get_session),
):
    """无资料时返回空字段，而不是 404；person 不存在才 404。"""
    person = await _require_person(session, person_id)
    had_creator = person.creator_id is not None
    creator = await ensure_creator_for_person(session, person)
    if not had_creator:
        await session.commit()
    return _profile_payload(person_id, creator, _profile_updated_at(creator))


@router.put("/{person_id}/profile")
async def save_person_profile(
    person_id: int,
    body: PersonProfileUpdate,
    session: AsyncSession = Depends(get_session),
):
    person = await _require_person(session, person_id)
    creator = await ensure_creator_for_person(session, person)
    updated_at = datetime.now(UTC).isoformat()
    links = [item.strip() for item in body.links if item.strip()][:20]
    creator.bio = body.bio.strip()
    creator.avatar_url = body.avatar_url.strip()
    creator.links = links_json(links)
    creator.updated_at = updated_at
    # 兼容镜像：旧表仍可读，但接口真源是 creators。
    await session.execute(
        text(
            "INSERT INTO person_profiles (person_id, bio, avatar_url, links, updated_at) "
            "VALUES (:person_id, :bio, :avatar_url, :links, :updated_at) "
            "ON CONFLICT(person_id) DO UPDATE SET "
            "bio = excluded.bio, avatar_url = excluded.avatar_url, "
            "links = excluded.links, updated_at = excluded.updated_at"
        ),
        {
            "person_id": person_id,
            "bio": creator.bio,
            "avatar_url": creator.avatar_url,
            "links": json.dumps(links, ensure_ascii=False),
            "updated_at": updated_at,
        },
    )
    await session.commit()
    return _profile_payload(person_id, creator, updated_at)
