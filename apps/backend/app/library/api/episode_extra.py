"""把剧集转为特典（保留文件与集封面，清除字幕关联）。"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.api.episode_edit import _discard_package_files
from app.library.application.packages.resource_package import default_library_store
from app.library.domain.type_profile import is_series_type
from app.shared.config import settings
from app.shared.db.db import get_session
from app.shared.models import StrictApiModel
from app.shared.runtime_paths import resolve_library_path

router = APIRouter(tags=['library-series-assets'])


class ExtraIds(StrictApiModel):
    ids: list[int] = Field(min_length=1, max_length=200)


class ExtraUpdate(StrictApiModel):
    title: str | None = Field(default=None, max_length=200)
    sort_index: int | None = Field(default=None, ge=0)
    cover_file_id: int | None = Field(default=None, ge=1)


@router.patch('/resources/{rid}/extras/{eid}')
async def update_extra(
    rid: int, eid: int, body: ExtraUpdate, session: AsyncSession = Depends(get_session)
) -> dict:
    row = (
        await session.execute(
            text('SELECT id, title, sort_index, cover_file_id FROM extras WHERE id=:id AND resource_id=:rid'),
            {'id': eid, 'rid': rid},
        )
    ).first()
    if row is None:
        raise HTTPException(404, '特典不存在')
    title = row[1] if body.title is None else body.title.strip()
    sort_index = row[2] if body.sort_index is None else body.sort_index
    cover_file_id = row[3] if body.cover_file_id is None else body.cover_file_id
    if body.cover_file_id is not None:
        owns = await session.scalar(
            text('SELECT 1 FROM files WHERE id=:fid AND resource_id=:rid'),
            {'fid': body.cover_file_id, 'rid': rid},
        )
        if owns is None:
            raise HTTPException(422, '封面文件不属于该作品')
    await session.execute(
        text('UPDATE extras SET title=:title, sort_index=:sort, cover_file_id=:cover WHERE id=:id'),
        {'title': title, 'sort': sort_index, 'cover': cover_file_id, 'id': eid},
    )
    await session.commit()
    return {'id': eid, 'title': title, 'sortIndex': sort_index, 'coverFileId': cover_file_id}


@router.post('/resources/{rid}/episodes/to-extra')
async def move_episodes_to_extras(
    rid: int, body: ExtraIds, session: AsyncSession = Depends(get_session)
):
    """把一集或多集整体转为特典：保留文件与集封面，清除字幕关联与备选版本。"""
    ids = list(dict.fromkeys(body.ids))
    await session.execute(text('BEGIN IMMEDIATE'))
    resource = await session.scalar(
        text("SELECT type FROM resources WHERE id=:rid AND status='active'"), {'rid': rid}
    )
    if not resource or not is_series_type(resource):
        raise HTTPException(404, '系列作品不存在')
    rows = (
        await session.execute(
            text(
                """SELECT e.id AS eid, e.file_id, e.cover_file_id, e.title,
                e.episode_number, f.role, f.path FROM episodes e
                JOIN files f ON f.id=e.file_id JOIN seasons s ON s.id=e.season_id
                WHERE e.id IN :ids AND s.resource_id=:rid"""
            ).bindparams(bindparam('ids', expanding=True)),
            {'ids': ids, 'rid': rid},
        )
    ).all()
    if len(rows) != len(ids):
        raise HTTPException(404, '剧集不存在')
    backup_count = int(
        await session.scalar(
            text('SELECT COUNT(*) FROM episode_files WHERE episode_id IN :ids').bindparams(
                bindparam('ids', expanding=True)
            ),
            {'ids': ids},
        )
        or 0
    )
    if backup_count:
        raise HTTPException(409, '该集还有备选版本，请先移除版本')
    next_index = int(
        await session.scalar(
            text('SELECT COALESCE(MAX(sort_index), -1) + 1 FROM extras WHERE resource_id=:rid'),
            {'rid': rid},
        )
        or 0
    )
    paths: set[Path] = set()
    for row in rows:
        title = row.title or f'第{row.episode_number}集'
        await session.execute(
            text(
                """INSERT INTO extras (resource_id, file_id, title, sort_index, status, cover_file_id)
                VALUES (:rid, :fid, :title, :sort, 'active', :cover)"""
            ),
            {
                'rid': rid,
                'fid': row.file_id,
                'title': title,
                'sort': next_index,
                'cover': row.cover_file_id,
            },
        )
        next_index += 1
        subs = (
            await session.execute(
                text(
                    """SELECT t.file_id, f.path FROM subtitle_tracks t
                    JOIN files f ON f.id=t.file_id WHERE t.episode_id=:eid"""
                ),
                {'eid': row.eid},
            )
        ).all()
        for sub in subs:
            paths.add(resolve_library_path(sub.path))
            await session.execute(
                text('DELETE FROM subtitle_tracks WHERE episode_id=:eid'), {'eid': row.eid}
            )
            await session.execute(
                text(
                    """DELETE FROM files WHERE id=:fid AND resource_id=:rid
                    AND role='subtitle' AND NOT EXISTS (SELECT 1 FROM subtitle_tracks WHERE file_id=:fid)"""
                ),
                {'fid': sub.file_id, 'rid': rid},
            )
        await session.execute(text('DELETE FROM episodes WHERE id=:eid'), {'eid': row.eid})
        if row.role != 'primary':
            await session.execute(
                text("UPDATE files SET role='extra' WHERE id=:fid"), {'fid': row.file_id}
            )
    await session.commit()
    _discard_package_files(paths, default_library_store(settings.db_path) / resource / str(rid))
    return {'count': len(rows)}
