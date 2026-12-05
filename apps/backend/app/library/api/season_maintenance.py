"""合并/拆分季：只移动剧集归属，不动文件。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, StrictInt
from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.domain.type_profile import is_series_type
from app.shared.db.db import get_session
from app.shared.models import StrictApiModel

router = APIRouter(tags=['library-series-assets'])

SeasonNumber = StrictInt


class SeasonMerge(StrictApiModel):
    source: SeasonNumber = Field(ge=0, le=9999)
    target: SeasonNumber = Field(ge=0, le=9999)


class SeasonSplit(StrictApiModel):
    season: SeasonNumber = Field(ge=0, le=9999)
    from_episode: int = Field(ge=0, le=9999)
    target: SeasonNumber = Field(ge=0, le=9999)


async def _series(session: AsyncSession, rid: int) -> str:
    resource = await session.scalar(
        text("SELECT type FROM resources WHERE id=:id AND status='active'"), {'id': rid}
    )
    if not resource or not is_series_type(resource):
        raise HTTPException(404, '系列作品不存在')
    return str(resource)


async def _season_id(session: AsyncSession, rid: int, number: int) -> int:
    season = await session.scalar(
        text('SELECT id FROM seasons WHERE resource_id=:rid AND season_number=:n'),
        {'rid': rid, 'n': number},
    )
    if season is None:
        raise HTTPException(404, '季不存在')
    return int(season)


@router.post('/resources/{rid}/seasons/merge')
async def merge_seasons(rid: int, body: SeasonMerge,
                        session: AsyncSession = Depends(get_session)) -> dict:
    await _series(session, rid)
    if body.source == body.target:
        raise HTTPException(422, '不能合并到同一季')
    source_id = await _season_id(session, rid, body.source)
    target_id = await _season_id(session, rid, body.target)
    conflict = await session.scalar(
        text("""SELECT COUNT(*) FROM episodes a JOIN episodes b
            ON a.episode_number=b.episode_number
            WHERE a.season_id=:source AND b.season_id=:target"""),
        {'source': source_id, 'target': target_id},
    )
    if conflict:
        raise HTTPException(409, '两季存在相同集号，请先调整集号')
    moved = await session.scalar(
        text('SELECT COUNT(*) FROM episodes WHERE season_id=:source'), {'source': source_id}
    )
    await session.execute(
        text('UPDATE episodes SET season_id=:target WHERE season_id=:source'),
        {'source': source_id, 'target': target_id},
    )
    await session.execute(text('DELETE FROM seasons WHERE id=:id'), {'id': source_id})
    await session.commit()
    return {'moved': int(moved or 0), 'source': body.source, 'target': body.target}


@router.post('/resources/{rid}/seasons/split')
async def split_season(rid: int, body: SeasonSplit,
                       session: AsyncSession = Depends(get_session)) -> dict:
    await _series(session, rid)
    if body.season == body.target:
        raise HTTPException(422, '目标季不能与原季相同')
    source_id = await _season_id(session, rid, body.season)
    target_id = await session.scalar(
        text('SELECT id FROM seasons WHERE resource_id=:rid AND season_number=:n'),
        {'rid': rid, 'n': body.target},
    )
    if target_id is None:
        target_id = int(
            await session.scalar(
                text("""INSERT INTO seasons(resource_id, season_number, title, sort_index)
                    VALUES(:rid, :n, :title, :n) RETURNING id"""),
                {'rid': rid, 'n': body.target, 'title': f'第{body.target}季'},
            )
            or 0
        )
    targets = (
        await session.execute(
            text('SELECT id, episode_number FROM episodes WHERE season_id=:sid'),
            {'sid': source_id},
        )
    ).all()
    moving = [row for row in targets if int(row[1]) >= body.from_episode]
    if not moving:
        raise HTTPException(422, '没有需要拆分的集')
    target_numbers = {
        int(row[0])
        for row in (
            await session.execute(
                text('SELECT episode_number FROM episodes WHERE season_id=:sid'),
                {'sid': target_id},
            )
        ).all()
    }
    if target_numbers & {int(row[1]) for row in moving}:
        raise HTTPException(409, '目标季已有相同集号，请先调整集号')
    ids = [int(row[0]) for row in moving]
    await session.execute(
        text('UPDATE episodes SET season_id=:sid WHERE id IN :ids').bindparams(
            bindparam('ids', expanding=True)
        ),
        {'sid': target_id, 'ids': ids},
    )
    await session.commit()
    return {'moved': len(ids), 'season': body.season, 'target': body.target}
