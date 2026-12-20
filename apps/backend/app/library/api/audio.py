"""音轨枚举与按轨播放。"""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.audio_schemas import (
    AudioOrganizeResult,
    AudioScrapeConfirmRequest,
    AudioScrapePreview,
    AudioScrapePreviewRequest,
    AudioScrapeSearchRequest,
    AudioScrapeSearchResult,
)
from app.library.application.audio_scrape import (
    AudioScrapeService,
    create_musicbrainz_provider,
)
from app.library.application.audio_tracks import ensure_remuxed_async, list_audio_tracks
from app.library.application.media_probe import probe_media
from app.library.domain.models import ResourceType
from app.library.domain.audio import (
    AudioAlbumDetail,
    AudioAlbumNotFoundError,
    AudioAlbumPage,
    AudioArtistDetail,
    AudioArtistPage,
    AudioRevisionConflictError,
    AudioScrapeUpstreamError,
    AudioTimeline,
    AudioTrackNotFoundError,
    AudioTrackPatch,
    AudioTrackPatchResult,
)
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.config import settings
from app.shared.db.db import get_session
from app.shared.media_auth import sign_media_path
from app.shared.runtime_paths import resolve_library_path

router = APIRouter(tags=["library-audio"])


class AudioTrackItem(BaseModel):
    index: int
    label: str
    language: str | None = None
    codec: str | None = None
    channels: int | None = None
    url: str


def _stream_path(resource_id: int, file_id: int, index: int) -> str:
    raw = f"/library/resources/{resource_id}/files/{file_id}/audio/{index}"
    return sign_media_path(raw) or raw


def _audio_repo(session: AsyncSession = Depends(get_session)) -> ResourceRepository:
    return ResourceRepository(session)


def _audio_scrape_service(
    repo: ResourceRepository = Depends(_audio_repo),
    gateway=Depends(create_musicbrainz_provider),
) -> AudioScrapeService:
    return AudioScrapeService(repo, gateway)


@router.post("/audio/organize", response_model=AudioOrganizeResult)
async def organize_existing_audio(
    repo: ResourceRepository = Depends(_audio_repo),
) -> AudioOrganizeResult:
    """把旧 audio 资源按文件标签补建到音乐专辑/艺术家（只处理尚无曲目行的）。

    旧库里的音频记录在导入时还没读专辑标签，所以不会出现在专辑/艺术家页；调用一次
    本接口即可用 ffprobe 重新读取本地文件标签并补建曲目，不联网、不动原文件。
    """
    session = repo.session
    rows = (
        await session.execute(
            text(
                "SELECT r.id, r.title, f.path FROM resources r "
                "JOIN files f ON f.resource_id = r.id AND f.role = 'primary' "
                "WHERE r.type = 'audio' AND r.status = 'active' "
                "AND NOT EXISTS (SELECT 1 FROM audio_tracks t WHERE t.resource_id = r.id) "
                "ORDER BY r.id"
            )
        )
    ).all()
    scanned = organized = skipped = 0
    for resource_id, title, raw_path in rows:
        scanned += 1
        try:
            local = resolve_library_path(str(raw_path))
            if not local.is_file():
                skipped += 1
                continue
            fields = await asyncio.to_thread(probe_media, ResourceType.AUDIO, local)
            if fields.audio_tags is None:
                skipped += 1
                continue
            await repo.ingest_local_audio(
                int(resource_id), fields.audio_tags, fallback_title=str(title or "")
            )
            await session.commit()
            organized += 1
        except Exception:
            await session.rollback()
            skipped += 1
    return AudioOrganizeResult(scanned=scanned, organized=organized, skipped=skipped)


@router.get("/audio/albums", response_model=AudioAlbumPage)
async def list_audio_albums(
    q: str | None = Query(default=None, max_length=200),
    artist_id: int | None = Query(default=None, alias="artistId", ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    repo: ResourceRepository = Depends(_audio_repo),
) -> AudioAlbumPage:
    """专辑列表；按发行日期倒序、未知日期最后。"""

    return await repo.list_audio_albums(
        q=q, artist_id=artist_id, limit=limit, offset=offset
    )


@router.get("/audio/albums/{album_id}", response_model=AudioAlbumDetail)
async def get_audio_album(
    album_id: int,
    repo: ResourceRepository = Depends(_audio_repo),
) -> AudioAlbumDetail:
    album = await repo.get_audio_album(album_id)
    if album is None:
        raise HTTPException(status_code=404, detail="audio album not found")
    return album


@router.get("/audio/artists", response_model=AudioArtistPage)
async def list_audio_artists(
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    repo: ResourceRepository = Depends(_audio_repo),
) -> AudioArtistPage:
    return await repo.list_audio_artists(q=q, limit=limit, offset=offset)


@router.get("/audio/artists/{artist_id}", response_model=AudioArtistDetail)
async def get_audio_artist(
    artist_id: int,
    repo: ResourceRepository = Depends(_audio_repo),
) -> AudioArtistDetail:
    artist = await repo.get_audio_artist(artist_id)
    if artist is None:
        raise HTTPException(status_code=404, detail="audio artist not found")
    return artist


@router.get("/audio/timeline", response_model=AudioTimeline)
async def get_audio_timeline(
    limit: int = Query(default=30, ge=1, le=100),
    cursor: str | None = None,
    year: int | None = Query(default=None, ge=1, le=9999),
    month: int | None = Query(default=None, ge=1, le=12),
    artist_id: int | None = Query(default=None, alias="artistId", ge=1),
    repo: ResourceRepository = Depends(_audio_repo),
) -> AudioTimeline:
    """按专辑发行日倒序分页；无发行日单列 unknownAlbums，不伪造日期。"""

    try:
        return await repo.audio_timeline(
            limit=limit, cursor=cursor, year=year, month=month, artist_id=artist_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.patch("/audio/tracks/{resource_id}", response_model=AudioTrackPatchResult)
async def patch_audio_track(
    resource_id: int,
    body: AudioTrackPatch,
    repo: ResourceRepository = Depends(_audio_repo),
) -> AudioTrackPatchResult:
    """手工改归属/曲序：albumId 是主键，不接受专辑名匹配。"""

    try:
        return await repo.patch_audio_track(resource_id, body)
    except AudioTrackNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AudioAlbumNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post(
    "/audio/albums/{album_id}/scrape/search",
    response_model=AudioScrapeSearchResult,
)
async def search_audio_album(
    album_id: int,
    body: AudioScrapeSearchRequest | None = None,
    service: AudioScrapeService = Depends(_audio_scrape_service),
) -> AudioScrapeSearchResult:
    """只读检索候选；不写专辑、艺术家或曲目。"""

    try:
        return await service.search(album_id, body.query if body is not None else None)
    except AudioAlbumNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AudioScrapeUpstreamError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post(
    "/audio/albums/{album_id}/scrape/preview",
    response_model=AudioScrapePreview,
)
async def preview_audio_album(
    album_id: int,
    body: AudioScrapePreviewRequest,
    service: AudioScrapeService = Depends(_audio_scrape_service),
) -> AudioScrapePreview:
    """拉取 release 并返回本地曲目映射；仍不写库。"""

    try:
        return await service.preview(album_id, body.mbid)
    except AudioAlbumNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AudioScrapeUpstreamError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post(
    "/audio/albums/{album_id}/scrape/confirm",
    response_model=AudioAlbumDetail,
)
async def confirm_audio_album(
    album_id: int,
    body: AudioScrapeConfirmRequest,
    service: AudioScrapeService = Depends(_audio_scrape_service),
) -> AudioAlbumDetail:
    """必须 confirmed=true 且 revision 匹配才写；默认只补缺，不覆盖已有编辑。"""

    try:
        return await service.confirm(album_id, body)
    except AudioAlbumNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AudioRevisionConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except AudioScrapeUpstreamError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get(
    "/resources/{resource_id}/files/{file_id}/audio-tracks",
    response_model=list[AudioTrackItem],
)
async def audio_tracks(
    resource_id: int,
    file_id: int,
    session: AsyncSession = Depends(get_session),
) -> list[AudioTrackItem]:
    resources = ResourceRepository(session)
    if not await resources.is_visible(resource_id):
        raise HTTPException(status_code=404, detail="file not found")
    row = await resources.get_file(resource_id, file_id)
    if row is None:
        raise HTTPException(status_code=404, detail="file not found")
    tracks = await asyncio.to_thread(list_audio_tracks, Path(str(row.path)))
    return [
        AudioTrackItem(
            index=int(track["index"]),
            label=str(track["label"]),
            language=track["language"],
            codec=track["codec"],
            channels=track["channels"],
            url=_stream_path(resource_id, file_id, int(track["index"])),
        )
        for track in tracks
    ]


@router.get("/resources/{resource_id}/files/{file_id}/audio/{index}")
async def audio_stream(
    resource_id: int,
    file_id: int,
    index: int,
    session: AsyncSession = Depends(get_session),
) -> FileResponse:
    resources = ResourceRepository(session)
    if not await resources.is_visible(resource_id):
        raise HTTPException(status_code=404, detail="file not found")
    row = await resources.get_file(resource_id, file_id)
    if row is None:
        raise HTTPException(status_code=404, detail="file not found")
    target = await ensure_remuxed_async(
        Path(str(row.path)), index, settings.db_path.parent
    )
    if target is None:
        raise HTTPException(status_code=422, detail="无法抽取该音轨")
    return FileResponse(target, media_type="video/x-matroska")
