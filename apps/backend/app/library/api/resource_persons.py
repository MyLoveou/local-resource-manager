"""资源与人物关联的角色（AV 女优/监督/厂牌等）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.db.db import get_session
from app.shared.models import StrictApiModel

router = APIRouter(tags=['library'])


class PersonRoleUpdate(StrictApiModel):
    """设置该资源下某人的角色；空串/null 表示清除。"""

    role: str | None = Field(default=None, max_length=20)


@router.patch('/resources/{rid}/persons/{pid}')
async def set_person_role(
    rid: int, pid: int, body: PersonRoleUpdate, session: AsyncSession = Depends(get_session)
):
    exists = await session.scalar(
        text("SELECT 1 FROM resources WHERE id=:rid AND status='active'"), {'rid': rid}
    )
    if not exists:
        raise HTTPException(404, '作品不存在')
    role = (body.role or '').strip() or None
    result = await session.execute(
        text('UPDATE resource_persons SET role=:role WHERE resource_id=:rid AND person_id=:pid'),
        {'role': role, 'rid': rid, 'pid': pid},
    )
    if not result.rowcount:
        raise HTTPException(404, '人物未关联到该作品')
    await session.commit()
    return {'personId': pid, 'role': role}
