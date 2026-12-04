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
from app.shared.log import logger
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


class EpisodeUpdate(StrictApiModel):
    """改季/改集号；缺省字段保持原值。"""

    season: int | None = Field(default=None, ge=0, le=9999)
    episode: int | None = Field(default=None, ge=0, le=9999)


class ReplaceFile(StrictApiModel):
    path: str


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


@router.patch('/resources/{rid}/episodes/{eid}')
async def update_episode(rid: int, eid: int, body: EpisodeUpdate,
                         session: AsyncSession = Depends(get_session)):
    """改季/改集号：同季集号冲突 409，目标季不存在时自动建季。"""
    if body.season is None and body.episode is None:
        raise HTTPException(400, '请指定要修改的季号或集号')
    await session.execute(text('BEGIN IMMEDIATE'))
    repo = ResourceRepository(session)
    resource = await repo.get(rid)
    if not resource or resource.status.value != 'active' or not is_series_type(resource.type):
        raise HTTPException(404, '系列作品不存在')
    current = (await session.execute(text("""SELECT e.file_id, e.episode_number, s.season_number
        FROM episodes e JOIN seasons s ON s.id=e.season_id
        WHERE e.id=:eid AND s.resource_id=:rid"""), {'eid':eid, 'rid':rid})).first()
    if not current:
        raise HTTPException(404, '剧集不存在')
    season_number = body.season if body.season is not None else int(current.season_number)
    episode_number = body.episode if body.episode is not None else int(current.episode_number)
    season = await repo.get_season(rid, season_number)
    if season is None:
        season = await repo.add_season(rid, season_number, sort_index=season_number, commit=False)
    conflict = await session.scalar(text(
        'SELECT id FROM episodes WHERE season_id=:sid AND episode_number=:ep AND id<>:eid'),
        {'sid':season.id, 'ep':episode_number, 'eid':eid})
    if conflict is not None:
        raise HTTPException(409, '该集已存在')
    await session.execute(text("""UPDATE episodes
        SET season_id=:sid, episode_number=:ep, sort_index=:ep WHERE id=:eid"""),
        {'sid':season.id, 'ep':episode_number, 'eid':eid})
    await session.commit()
    return {'id':eid, 'season':season_number, 'episode':episode_number,
            'seasonId':season.id, 'fileId':current.file_id}


@router.post('/resources/{rid}/episodes/{eid}/replace')
async def replace_episode_file(rid: int, eid: int, body: ReplaceFile,
                               session: AsyncSession = Depends(get_session)):
    """用新视频替换某一集的物理文件，保留集封面并迁移字幕关联与播放进度。"""
    src = Path(body.path)
    if not src.is_file() or src.suffix.lower() not in VIDEO_EXTENSIONS:
        raise HTTPException(400, '请选择视频文件')
    store = default_library_store(settings.db_path)
    store.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=store, prefix='.replace-', delete=False) as stream:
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
        row = (await session.execute(text("""SELECT e.file_id, e.episode_number, s.season_number,
                f.path AS video_path, f.role, f.duration, f.width, f.height, f.codec,
                f.fps, f.bitrate
            FROM episodes e JOIN seasons s ON s.id=e.season_id JOIN files f ON f.id=e.file_id
            WHERE e.id=:eid AND s.resource_id=:rid"""), {'eid':eid, 'rid':rid})).first()
        if not row:
            raise HTTPException(404, '剧集不存在')
        old_file_id = int(row.file_id)
        old_video = Path(str(row.video_path))
        # 仅排除旧文件自身：同内容重复选择仍算「替换」，走下面的唯一键让位逻辑
        duplicate = await session.scalar(text(
            'SELECT id FROM files WHERE sha256=:sha AND id<>:fid LIMIT 1'),
            {'sha':digest, 'fid':old_file_id})
        if duplicate is not None:
            raise HTTPException(409, '文件已在库中')
        # 旧文件仍被其他集/特典/封面引用时不能删行，避免级联丢掉别的条目
        refs = await session.scalar(text("""SELECT
            (SELECT COUNT(*) FROM episodes WHERE file_id=:fid AND id<>:eid)
          + (SELECT COUNT(*) FROM extras WHERE file_id=:fid)
          + (SELECT COUNT(*) FROM episodes WHERE cover_file_id=:fid)
          + (SELECT COUNT(*) FROM seasons WHERE cover_file_id=:fid)
          + (SELECT COUNT(*) FROM extras WHERE cover_file_id=:fid)"""),
            {'fid':old_file_id, 'eid':eid})
        if refs:
            raise HTTPException(409, '文件仍被其他条目引用')
        parent = old_video.parent
        parent.mkdir(parents=True, exist_ok=True)
        season_number = int(row.season_number)
        episode_number = int(row.episode_number)
        dest = parent / f'S{season_number:02d}E{episode_number:02d}-{uuid4().hex}{src.suffix.lower()}'
        stage.replace(dest)
        # files.sha256 有唯一约束：同内容替换先让旧行的哈希位，再插新行
        await session.execute(text('UPDATE files SET sha256=NULL WHERE id=:fid'), {'fid':old_file_id})
        file = await repo.add_file(
            rid, path=str(dest), sha256=digest, size=size, format_=src.suffix[1:].lower(),
            role=row.role, duration=row.duration, width=row.width, height=row.height,
            codec=row.codec, fps=row.fps, bitrate=row.bitrate, commit=False)
        await session.execute(text('UPDATE episodes SET file_id=:new WHERE id=:eid'),
                              {'new':file.id, 'eid':eid})
        # 字幕关联按集绑定（episode_id 不动）；仅当关联指向旧视频行时才改指新文件
        await session.execute(text('UPDATE subtitle_tracks SET file_id=:new WHERE file_id=:old'),
                              {'new':file.id, 'old':old_file_id})
        await session.execute(text('UPDATE playback_progress SET file_id=:new WHERE file_id=:old'),
                              {'new':file.id, 'old':old_file_id})
        await session.execute(text('DELETE FROM files WHERE id=:old AND resource_id=:rid'),
                              {'old':old_file_id, 'rid':rid})
        await session.commit()
        dest = None
        # 库行提交后再删旧盘文件；只删仍在作品包内的路径
        _discard_package_files({old_video}, store / resource.type.value / str(rid))
        return {'id':file.id, 'path':file.path, 'sha256':file.sha256, 'size':file.size,
                'format':file.format, 'role':file.role}
    finally:
        stage.unlink(missing_ok=True)
        if dest is not None:
            dest.unlink(missing_ok=True)


def _package_file(path: Path, package_root: Path) -> bool:
    """路径解析后仍在本次操作的作品包内，才允许删盘。"""
    try:
        path.resolve().relative_to(package_root.resolve())
    except (OSError, ValueError):
        return False
    return True


def _discard_package_files(paths: set[Path], package_root: Path) -> None:
    """提交后删库内文件；只删还在包内的文件，失败只告警（DB 已是准状态）。"""
    for path in paths:
        try:
            if _package_file(path, package_root) and path.is_file():
                path.unlink()
        except OSError as exc:
            logger.warning('删除剧集文件失败 %s: %s', path, exc)


@router.delete('/resources/{rid}/episodes/{eid}', status_code=204)
async def remove_episode(rid: int, eid: int, session: AsyncSession = Depends(get_session)):
    await session.execute(text('BEGIN IMMEDIATE'))
    params = {'rid':rid, 'eid':eid}
    row = (await session.execute(text("""SELECT e.file_id, e.cover_file_id, f.role, f.path, r.type FROM episodes e
        JOIN files f ON f.id=e.file_id JOIN seasons s ON s.id=e.season_id
        JOIN resources r ON r.id=s.resource_id WHERE e.id=:eid AND r.id=:rid AND r.status='active'"""),params)).first()
    if not row:
        raise HTTPException(404, '剧集不存在')
    subtitles = list((await session.execute(text("""SELECT t.file_id, f.path FROM subtitle_tracks t
        JOIN files f ON f.id=t.file_id WHERE t.episode_id=:eid"""),params)).all())
    cover_path = None
    if row.cover_file_id is not None:
        cover_path = await session.scalar(text('SELECT path FROM files WHERE id=:id'),
                                          {'id':row.cover_file_id})

    paths: set[Path] = {Path(row.path)}
    paths.update(Path(item.path) for item in subtitles)
    if cover_path:
        paths.add(Path(cover_path))

    # 显式清子行：不依赖连接是否打开 foreign_keys（测试库与外部工具可能没开）
    await session.execute(text('DELETE FROM subtitle_tracks WHERE episode_id=:eid'), params)
    await session.execute(text('DELETE FROM playback_progress WHERE file_id=:id'), {'id':row.file_id})
    await session.execute(text('DELETE FROM episodes WHERE id=:eid'), params)
    await session.execute(text('DELETE FROM files WHERE id=:id AND resource_id=:rid'), {'id':row.file_id,'rid':rid})
    # 集封面/集字幕文件只在该文件已无任何引用时删；同名字幕挂多集或封面被季/特典复用时保留
    deletable: dict[int, str] = {}
    if row.cover_file_id is not None and cover_path is not None:
        deletable[row.cover_file_id] = cover_path
    for item in subtitles:
        deletable.setdefault(item.file_id, str(item.path))
    for fid, path in deletable.items():
        result = await session.execute(text("""DELETE FROM files WHERE id=:id AND resource_id=:rid
            AND role IN ('subtitle','episode_cover')
            AND NOT EXISTS (SELECT 1 FROM subtitle_tracks WHERE file_id=:id)
            AND NOT EXISTS (SELECT 1 FROM episodes WHERE cover_file_id=:id)
            AND NOT EXISTS (SELECT 1 FROM seasons WHERE cover_file_id=:id)
            AND NOT EXISTS (SELECT 1 FROM extras WHERE cover_file_id=:id)"""), {'id':fid,'rid':rid})
        if not result.rowcount:
            paths.discard(Path(path))
    if row.role == 'primary':
        await session.execute(text("""UPDATE files SET role='primary' WHERE id=(
            SELECT id FROM files WHERE resource_id=:rid AND role IN ('episode','extra') ORDER BY role,id LIMIT 1)"""),params)
    await session.commit()
    _discard_package_files(paths, default_library_store(settings.db_path) / row.type / str(rid))
