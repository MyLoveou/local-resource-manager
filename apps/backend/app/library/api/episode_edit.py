"""Edit the episode membership of an existing series."""
import asyncio
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.config import settings
from app.shared.db.db import get_session
from app.shared.models import StrictApiModel
from app.library.application.ingest.fingerprint import hash_file
from app.library.application.packages.resource_package import default_library_store
from app.library.domain.type_profile import VIDEO_EXTENSIONS, is_series_type
from app.library.infrastructure.repositories import ResourceRepository

router = APIRouter(tags=['library-series-assets'])


class NewEpisode(StrictApiModel):
    path: str
    season: int = Field(ge=0, le=9999)
    episode: int = Field(ge=0, le=9999)


@router.post('/resources/{rid}/episodes', status_code=201)
async def append_episode(rid: int, body: NewEpisode, session: AsyncSession = Depends(get_session)):
    src = Path(body.path)
    if not src.is_file() or src.suffix.lower() not in VIDEO_EXTENSIONS:
        raise HTTPException(400, '请选择视频文件')
    store = default_library_store(settings.db_path)
    store.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=store, prefix='.append-', delete=False) as stream:
        stage = Path(stream.name)
    dest = None
    try:
        await asyncio.to_thread(shutil.copyfile, src, stage)
        digest, size = await asyncio.to_thread(hash_file, stage)
        await session.execute(text('BEGIN IMMEDIATE'))
        repo = ResourceRepository(session)
        resource = await repo.get(rid)
        if not resource or resource.status.value != 'active' or not is_series_type(resource.type):
            raise HTTPException(404, '系列作品不存在')
        season = await repo.get_season(rid, body.season)
        if await repo.file_exists_by_sha256(digest):
            raise HTTPException(409, '文件已在库中')
        if season is None:
            season = await repo.add_season(rid, body.season, sort_index=body.season, commit=False)
        slot = {'sid':season.id, 'ep':body.episode}
        if await session.scalar(text('SELECT id FROM episodes WHERE season_id=:sid AND episode_number=:ep'), slot):
            raise HTTPException(409, '该集已存在')
        parent = store / resource.type.value / str(rid) / 'seasons' / f'{body.season:02d}'
        parent.mkdir(parents=True, exist_ok=True)
        dest = parent / f'S{body.season:02d}E{body.episode:02d}-{uuid4().hex}{src.suffix.lower()}'
        stage.replace(dest)
        primary = await session.scalar(text("SELECT id FROM files WHERE resource_id=:id AND role='primary' LIMIT 1"), {'id':rid})
        file = await repo.add_file(rid, path=str(dest), sha256=digest, size=size, format_=src.suffix[1:].lower(),
                                   role='episode' if primary else 'primary', commit=False)
        ep = await repo.add_episode(season.id, file.id, body.episode, sort_index=body.episode, commit=False)
        episode_id = ep.id
        await session.commit()
        dest = None
        return {'id':episode_id}
    finally:
        stage.unlink(missing_ok=True)
        if dest is not None:
            dest.unlink(missing_ok=True)


@router.delete('/resources/{rid}/episodes/{eid}', status_code=204)
async def remove_episode(rid: int, eid: int, session: AsyncSession = Depends(get_session)):
    await session.execute(text('BEGIN IMMEDIATE'))
    params = {'rid':rid, 'eid':eid}
    row = (await session.execute(text("""SELECT e.file_id, e.cover_file_id, f.role FROM episodes e
        JOIN files f ON f.id=e.file_id JOIN seasons s ON s.id=e.season_id
        JOIN resources r ON r.id=s.resource_id WHERE e.id=:eid AND r.id=:rid AND r.status='active'"""),params)).first()
    if not row:
        raise HTTPException(404, '剧集不存在')
    subtitles = list((await session.scalars(text('SELECT file_id FROM subtitle_tracks WHERE episode_id=:eid'),params)).all())
    await session.execute(text('DELETE FROM episodes WHERE id=:eid'),params)
    await session.execute(text('DELETE FROM files WHERE id=:id AND resource_id=:rid'), {'id':row.file_id,'rid':rid})
    for fid in [row.cover_file_id, *subtitles]:
        await session.execute(text("""DELETE FROM files WHERE id=:id AND resource_id=:rid AND role IN ('subtitle','episode_cover')
            AND NOT EXISTS (SELECT 1 FROM subtitle_tracks WHERE file_id=:id)
            AND NOT EXISTS (SELECT 1 FROM episodes WHERE cover_file_id=:id)"""), {'id':fid,'rid':rid})
    if row.role == 'primary':
        await session.execute(text("""UPDATE files SET role='primary' WHERE id=(
            SELECT id FROM files WHERE resource_id=:rid AND role IN ('episode','extra') ORDER BY role,id LIMIT 1)"""),params)
    await session.commit()
