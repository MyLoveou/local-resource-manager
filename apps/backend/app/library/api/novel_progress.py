"""小说阅读进度：原文模式与文本模式共用的位置记录。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.api.novel_common import now_iso
from app.shared.db.db import get_session
from app.shared.models import ApiModel

router = APIRouter(tags=['library'])


class NovelProgressIn(ApiModel):
    mode: str = 'native'
    locator_type: str = 'text'
    locator: str | None = None
    percent: float = 0.0


class NovelProgressOut(NovelProgressIn):
    updated_at: str | None = None


@router.get('/resources/{rid}/novel/progress')
async def get_progress(
    rid: int, session: AsyncSession = Depends(get_session)
) -> NovelProgressOut:
    row = (
        await session.execute(
            text(
                'SELECT mode, locator_type, locator, percent, updated_at FROM novel_progress '
                'WHERE resource_id = :rid'
            ),
            {'rid': rid},
        )
    ).first()
    if row is None:
        return NovelProgressOut(mode='native', locator_type='text', locator=None, percent=0)
    return NovelProgressOut(
        mode=row.mode,
        locator_type=row.locator_type,
        locator=row.locator,
        percent=float(row.percent),
        updated_at=row.updated_at,
    )


@router.put('/resources/{rid}/novel/progress')
async def save_progress(
    rid: int,
    body: NovelProgressIn,
    session: AsyncSession = Depends(get_session),
) -> NovelProgressOut:
    if body.mode not in {'native', 'text'}:
        raise HTTPException(422, 'mode 只能是 native 或 text')
    if body.locator_type not in {'text', 'pdf', 'epub'}:
        raise HTTPException(422, 'locator_type 只能是 text/pdf/epub')
    percent = max(0.0, min(1.0, float(body.percent)))
    when = now_iso()
    await session.execute(
        text(
            'INSERT INTO novel_progress(resource_id,mode,locator_type,locator,percent,updated_at) '
            'VALUES (:rid,:mode,:locator_type,:locator,:percent,:when) '
            'ON CONFLICT(resource_id) DO UPDATE SET '
            'mode=excluded.mode,locator_type=excluded.locator_type,'
            'locator=excluded.locator,percent=excluded.percent,updated_at=excluded.updated_at'
        ),
        {
            'rid': rid,
            'mode': body.mode,
            'locator_type': body.locator_type,
            'locator': body.locator,
            'percent': percent,
            'when': when,
        },
    )
    await session.commit()
    return NovelProgressOut(
        mode=body.mode,
        locator_type=body.locator_type,
        locator=body.locator,
        percent=percent,
        updated_at=when,
    )
