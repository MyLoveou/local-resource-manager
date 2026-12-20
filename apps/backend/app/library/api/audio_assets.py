"""音频封面与艺术家头像：本机图片入库、移除与签名媒体读取。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from app.library.api.deps import get_repos
from app.library.application.audio_schemas import AudioImageSetRequest
from app.library.domain.audio import (
    AudioAlbumDetail,
    AudioAlbumNotFoundError,
    AudioArtistDetail,
    AudioArtistNotFoundError,
    AudioImageError,
)

router = APIRouter(tags=["library-audio-assets"])
_MEDIA_TYPES = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def _audio_asset_repo(repos: tuple[Any, Any] = Depends(get_repos)) -> Any:
    return repos[0]


def _image_response(path: Path) -> FileResponse:
    response = FileResponse(path, media_type=_MEDIA_TYPES.get(path.suffix.lower()))
    response.headers["Cache-Control"] = "private, max-age=60"
    return response


@router.get("/audio/albums/{album_id}/cover/content")
async def get_audio_album_cover(
    album_id: int,
    repo: Any = Depends(_audio_asset_repo),
) -> FileResponse:
    path = await repo.get_audio_album_cover_path(album_id)
    if path is None:
        raise HTTPException(status_code=404, detail="audio album cover not found")
    return _image_response(path)


@router.put("/audio/albums/{album_id}/cover", response_model=AudioAlbumDetail)
async def put_audio_album_cover(
    album_id: int,
    body: AudioImageSetRequest,
    repo: Any = Depends(_audio_asset_repo),
) -> AudioAlbumDetail:
    try:
        return await repo.set_audio_album_cover(album_id, body.path)
    except AudioAlbumNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AudioImageError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/audio/albums/{album_id}/cover", response_model=AudioAlbumDetail)
async def delete_audio_album_cover(
    album_id: int,
    repo: Any = Depends(_audio_asset_repo),
) -> AudioAlbumDetail:
    try:
        return await repo.remove_audio_album_cover(album_id)
    except AudioAlbumNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/audio/artists/{artist_id}/image/content")
async def get_audio_artist_image(
    artist_id: int,
    repo: Any = Depends(_audio_asset_repo),
) -> FileResponse:
    path = await repo.get_audio_artist_image_path(artist_id)
    if path is None:
        raise HTTPException(status_code=404, detail="audio artist image not found")
    return _image_response(path)


@router.put("/audio/artists/{artist_id}/image", response_model=AudioArtistDetail)
async def put_audio_artist_image(
    artist_id: int,
    body: AudioImageSetRequest,
    repo: Any = Depends(_audio_asset_repo),
) -> AudioArtistDetail:
    try:
        return await repo.set_audio_artist_image(artist_id, body.path)
    except AudioArtistNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AudioImageError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/audio/artists/{artist_id}/image", response_model=AudioArtistDetail)
async def delete_audio_artist_image(
    artist_id: int,
    repo: Any = Depends(_audio_asset_repo),
) -> AudioArtistDetail:
    try:
        return await repo.remove_audio_artist_image(artist_id)
    except AudioArtistNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
