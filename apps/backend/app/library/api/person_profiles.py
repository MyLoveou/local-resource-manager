"""扮演者/人物资料：简介、头像、链接。

与 authors 的 author_profiles 类似，资料单独存 person_profiles，
不写回 persons 表；链接以 JSON 字符串落库，对外返回列表。
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.infrastructure.orm import PersonRow
from app.shared.db.db import get_session

router = APIRouter(prefix="/persons", tags=["library-persons"])


class PersonProfileUpdate(BaseModel):
    bio: str = Field(default="", max_length=4000)
    avatar_url: str = Field(default="", max_length=1000)
    links: list[str] = Field(default_factory=list, max_length=20)


def _profile_payload(person_id: int, row: dict | None) -> dict:
    links: list[str] = []
    if row:
        try:
            raw = json.loads(row.get("links") or "[]")
            if isinstance(raw, list):
                links = [str(item) for item in raw if str(item).strip()]
        except (TypeError, ValueError):
            links = []
    return {
        "personId": person_id,
        "bio": (row or {}).get("bio") or "",
        "avatarUrl": (row or {}).get("avatar_url") or "",
        "links": links,
        "updatedAt": (row or {}).get("updated_at"),
    }


async def _require_person(session: AsyncSession, person_id: int) -> PersonRow:
    person = await session.get(PersonRow, person_id)
    if person is None:
        raise HTTPException(status_code=404, detail="person not found")
    return person


async def _fetch_profile(session: AsyncSession, person_id: int) -> dict | None:
    row = (
        await session.execute(
            text(
                "SELECT person_id, bio, avatar_url, links, updated_at "
                "FROM person_profiles WHERE person_id = :person_id"
            ),
            {"person_id": person_id},
        )
    ).mappings().first()
    return dict(row) if row else None


@router.get("/{person_id}/profile")
async def get_person_profile(
    person_id: int,
    session: AsyncSession = Depends(get_session),
):
    """无资料时返回空字段，而不是 404；person 不存在才 404。"""
    await _require_person(session, person_id)
    return _profile_payload(person_id, await _fetch_profile(session, person_id))


@router.put("/{person_id}/profile")
async def save_person_profile(
    person_id: int,
    body: PersonProfileUpdate,
    session: AsyncSession = Depends(get_session),
):
    await _require_person(session, person_id)
    updated_at = datetime.now(UTC).isoformat()
    links = [item.strip() for item in body.links if item.strip()][:20]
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
            "bio": body.bio.strip(),
            "avatar_url": body.avatar_url.strip(),
            "links": json.dumps(links, ensure_ascii=False),
            "updated_at": updated_at,
        },
    )
    await session.commit()
    return _profile_payload(person_id, await _fetch_profile(session, person_id))
