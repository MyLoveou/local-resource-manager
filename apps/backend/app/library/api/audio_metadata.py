"""艺术家 / 曲目录音的 MusicBrainz 搜索、只读预览与显式确认接口。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.library.api.deps import get_repos
from app.library.application.audio_schemas import (
    AudioArtistScrapeConfirmRequest,
    AudioArtistScrapePreview,
    AudioArtistScrapeSearchResult,
    AudioRecordingScrapeConfirmRequest,
    AudioRecordingScrapePreview,
    AudioRecordingScrapeSearchResult,
    AudioScrapePreviewRequest,
    AudioScrapeSearchRequest,
)
from app.library.application.audio_scrape import (
    AudioScrapeService,
    create_musicbrainz_provider,
)
from app.library.domain.audio import (
    AudioArtistDetail,
    AudioArtistNotFoundError,
    AudioRevisionConflictError,
    AudioScrapeUpstreamError,
    AudioTrack,
    AudioTrackNotFoundError,
)

router = APIRouter(tags=["library-audio-metadata"])


def _metadata_repo(repos: tuple[Any, Any] = Depends(get_repos)) -> Any:
    return repos[0]


def _metadata_service(
    repo: Any = Depends(_metadata_repo),
    gateway=Depends(create_musicbrainz_provider),
) -> AudioScrapeService:
    return AudioScrapeService(repo, gateway)


def _raise_http(exc: Exception) -> None:
    if isinstance(exc, (AudioArtistNotFoundError, AudioTrackNotFoundError)):
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if isinstance(exc, AudioRevisionConflictError):
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if isinstance(exc, AudioScrapeUpstreamError):
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    raise exc


@router.post(
    "/audio/artists/{artist_id}/scrape/search",
    response_model=AudioArtistScrapeSearchResult,
)
async def search_audio_artist(
    artist_id: int,
    body: AudioScrapeSearchRequest | None = None,
    service: AudioScrapeService = Depends(_metadata_service),
) -> AudioArtistScrapeSearchResult:
    try:
        return await service.search_artists(artist_id, body.query if body is not None else None)
    except (
        AudioArtistNotFoundError,
        AudioRevisionConflictError,
        AudioScrapeUpstreamError,
    ) as exc:
        _raise_http(exc)
        raise AssertionError("unreachable")


@router.post(
    "/audio/artists/{artist_id}/scrape/preview",
    response_model=AudioArtistScrapePreview,
)
async def preview_audio_artist(
    artist_id: int,
    body: AudioScrapePreviewRequest,
    service: AudioScrapeService = Depends(_metadata_service),
) -> AudioArtistScrapePreview:
    try:
        return await service.preview_artist(artist_id, body.mbid)
    except (
        AudioArtistNotFoundError,
        AudioRevisionConflictError,
        AudioScrapeUpstreamError,
    ) as exc:
        _raise_http(exc)
        raise AssertionError("unreachable")


@router.post(
    "/audio/artists/{artist_id}/scrape/confirm",
    response_model=AudioArtistDetail,
)
async def confirm_audio_artist(
    artist_id: int,
    body: AudioArtistScrapeConfirmRequest,
    service: AudioScrapeService = Depends(_metadata_service),
) -> AudioArtistDetail:
    try:
        return await service.confirm_artist(artist_id, body)
    except (
        AudioArtistNotFoundError,
        AudioRevisionConflictError,
        AudioScrapeUpstreamError,
    ) as exc:
        _raise_http(exc)
        raise AssertionError("unreachable")


@router.post(
    "/audio/tracks/{resource_id}/scrape/search",
    response_model=AudioRecordingScrapeSearchResult,
)
async def search_audio_recording(
    resource_id: int,
    body: AudioScrapeSearchRequest | None = None,
    service: AudioScrapeService = Depends(_metadata_service),
) -> AudioRecordingScrapeSearchResult:
    try:
        return await service.search_recordings(
            resource_id, body.query if body is not None else None
        )
    except (
        AudioTrackNotFoundError,
        AudioRevisionConflictError,
        AudioScrapeUpstreamError,
    ) as exc:
        _raise_http(exc)
        raise AssertionError("unreachable")


@router.post(
    "/audio/tracks/{resource_id}/scrape/preview",
    response_model=AudioRecordingScrapePreview,
)
async def preview_audio_recording(
    resource_id: int,
    body: AudioScrapePreviewRequest,
    service: AudioScrapeService = Depends(_metadata_service),
) -> AudioRecordingScrapePreview:
    try:
        return await service.preview_recording(resource_id, body.mbid)
    except (
        AudioTrackNotFoundError,
        AudioRevisionConflictError,
        AudioScrapeUpstreamError,
    ) as exc:
        _raise_http(exc)
        raise AssertionError("unreachable")


@router.post(
    "/audio/tracks/{resource_id}/scrape/confirm",
    response_model=AudioTrack,
)
async def confirm_audio_recording(
    resource_id: int,
    body: AudioRecordingScrapeConfirmRequest,
    service: AudioScrapeService = Depends(_metadata_service),
) -> AudioTrack:
    try:
        return await service.confirm_recording(resource_id, body)
    except (
        AudioTrackNotFoundError,
        AudioRevisionConflictError,
        AudioScrapeUpstreamError,
    ) as exc:
        _raise_http(exc)
        raise AssertionError("unreachable")
