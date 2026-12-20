"""资源与人物关联的角色（AV 女优/监督/厂牌等）与角色名。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.db.db import get_session
from app.shared.models import StrictApiModel

router = APIRouter(tags=['library'])


class PersonRoleUpdate(StrictApiModel):
    """设置该资源下某人的角色/角色名；空串/null 表示清除，未传字段保持不变。"""

    role: str | None = Field(default=None, max_length=20)
    character: str | None = Field(default=None, max_length=120)


@router.patch('/resources/{rid}/persons/{pid}')
async def set_person_role(
    rid: int, pid: int, body: PersonRoleUpdate, session: AsyncSession = Depends(get_session)
):
    exists = await session.scalar(
        text("SELECT 1 FROM resources WHERE id=:rid AND status='active'"), {'rid': rid}
    )
    if not exists:
        raise HTTPException(404, '作品不存在')
    current = (
        await session.execute(
            text(
                'SELECT role, character FROM resource_persons '
                'WHERE resource_id=:rid AND person_id=:pid'
            ),
            {'rid': rid, 'pid': pid},
        )
    ).first()
    if current is None:
        raise HTTPException(404, '人物未关联到该作品')
    role = current[0]
    character = current[1]
    if 'role' in body.model_fields_set:
        role = (body.role or '').strip() or None
    if 'character' in body.model_fields_set:
        character = (body.character or '').strip() or None
    await session.execute(
        text(
            'UPDATE resource_persons SET role=:role, character=:character '
            'WHERE resource_id=:rid AND person_id=:pid'
        ),
        {'role': role, 'character': character, 'rid': rid, 'pid': pid},
    )
    await session.commit()
    return {'personId': pid, 'role': role, 'character': character}
