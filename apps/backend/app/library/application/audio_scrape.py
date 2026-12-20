"""音频专辑的 MusicBrainz 检索、预览与显式确认编排。"""

from __future__ import annotations

from typing import Protocol

from app.library.application.audio_schemas import (
    AudioArtistScrapeConfirmRequest,
    AudioArtistScrapePreview,
    AudioArtistScrapeSearchResult,
    AudioRecordingScrapeConfirmRequest,
    AudioRecordingScrapePreview,
    AudioRecordingScrapeSearchResult,
    AudioScrapeCandidate,
    AudioScrapeConfirmRequest,
    AudioScrapePreview,
    AudioScrapeSearchResult,
    AudioScrapeTrackMapping,
    audio_artist_detail_from_draft,
    audio_artist_summary_from_draft,
    audio_recording_detail_from_draft,
    audio_recording_summary_from_draft,
    audio_scrape_release_from_draft,
)
from app.library.domain.audio import (
    AudioAlbumDetail,
    AudioAlbumNotFoundError,
    AudioArtistDetail,
    AudioArtistNotFoundError,
    AudioRevisionConflictError,
    AudioScrapeUpstreamError,
    AudioTrack,
    AudioTrackNotFoundError,
)
from app.library.domain.audio_scrape import (
    AudioArtistDetailDraft,
    AudioArtistSummaryDraft,
    AudioRecordingDetailDraft,
    AudioRecordingSummaryDraft,
    AudioReleaseDraft,
    AudioReleaseSummaryDraft,
    LocalAudioTrackKey,
    match_audio_tracks,
)
from app.scrape.application.providers.musicbrainz import MusicBrainzProvider


class AudioMetadataGateway(Protocol):
    async def search_releases(self, query: str) -> list[AudioReleaseSummaryDraft]: ...

    async def detail_release(self, key: str) -> AudioReleaseDraft: ...

    async def search_artists(self, query: str) -> list[AudioArtistSummaryDraft]: ...

    async def detail_artist(self, key: str) -> AudioArtistDetailDraft: ...

    async def search_recordings(self, query: str) -> list[AudioRecordingSummaryDraft]: ...

    async def detail_recording(self, key: str) -> AudioRecordingDetailDraft: ...


class AudioOrganizationStore(Protocol):
    async def get_audio_album(self, album_id: int) -> AudioAlbumDetail | None: ...

    async def apply_audio_musicbrainz(
        self,
        album_id: int,
        release: AudioReleaseDraft,
        *,
        expected_revision: int,
        overwrite: bool = False,
    ) -> AudioAlbumDetail: ...

    async def get_audio_artist(self, artist_id: int) -> AudioArtistDetail | None: ...

    async def get_audio_track(self, resource_id: int) -> AudioTrack | None: ...

    async def apply_audio_artist_musicbrainz(
        self,
        artist_id: int,
        draft: AudioArtistDetailDraft,
        *,
        overwrite: bool = False,
    ) -> AudioArtistDetail: ...

    async def apply_audio_track_musicbrainz(
        self,
        resource_id: int,
        draft: AudioRecordingDetailDraft,
        *,
        overwrite: bool = False,
    ) -> AudioTrack: ...


def create_musicbrainz_provider() -> MusicBrainzProvider:
    """FastAPI 依赖工厂；测试用 dependency_overrides 注入 MockTransport 客户端。"""

    return MusicBrainzProvider()


def _lucene_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _album_query(album: AudioAlbumDetail) -> str:
    title = _lucene_escape(album.title.strip())
    artists = " ".join(
        _lucene_escape((artist.credit or artist.name).strip())
        for artist in album.artists
        if (artist.credit or artist.name).strip()
    )
    query = f'release:"{title}"'
    if artists:
        query += f' AND artist:"{artists}"'
    return query


class AudioScrapeService:
    def __init__(self, store: AudioOrganizationStore, gateway: AudioMetadataGateway) -> None:
        self._store = store
        self._gateway = gateway

    async def _album(self, album_id: int) -> AudioAlbumDetail:
        album = await self._store.get_audio_album(album_id)
        if album is None:
            raise AudioAlbumNotFoundError("音频专辑不存在")
        return album

    async def search(
        self, album_id: int, query: str | None = None
    ) -> AudioScrapeSearchResult:
        album = await self._album(album_id)
        text = (query or "").strip() or _album_query(album)
        try:
            candidates = await self._gateway.search_releases(text)
        except Exception as exc:  # noqa: BLE001 - 统一映射为上游失败
            raise AudioScrapeUpstreamError("MusicBrainz 搜索失败") from exc
        return AudioScrapeSearchResult(
            items=[
                AudioScrapeCandidate(
                    mbid=item.mbid,
                    title=item.title,
                    artist_credit=item.artist_credit,
                    release_date=item.release_date,
                    release_group_mbid=item.release_group_mbid,
                    score=item.score,
                )
                for item in candidates
            ]
        )

    async def preview(self, album_id: int, mbid: str) -> AudioScrapePreview:
        album = await self._album(album_id)
        try:
            release = await self._gateway.detail_release(mbid)
        except Exception as exc:  # noqa: BLE001
            raise AudioScrapeUpstreamError("MusicBrainz 详情读取失败") from exc
        local_keys = [
            LocalAudioTrackKey(
                resource_id=track.resource_id,
                title=track.title,
                disc_number=track.disc_number,
                track_number=track.track_number,
            )
            for track in album.tracks
        ]
        matched = match_audio_tracks(local_keys, release.tracks)
        mappings = []
        for track in album.tracks:
            assigned = matched.get(track.resource_id)
            mappings.append(
                AudioScrapeTrackMapping(
                    resource_id=track.resource_id,
                    matched=assigned is not None,
                    match_by=assigned[1] if assigned is not None else None,
                    candidate_index=assigned[0] if assigned is not None else None,
                )
            )
        return AudioScrapePreview(
            album=album,
            release=audio_scrape_release_from_draft(release),
            mappings=mappings,
            expected_revision=album.revision,
        )

    async def confirm(
        self, album_id: int, request: AudioScrapeConfirmRequest
    ) -> AudioAlbumDetail:
        album = await self._album(album_id)
        if album.revision != request.expected_revision:
            raise AudioRevisionConflictError("专辑在预览后已变化，请重新预览")
        if album.mbid and album.mbid.casefold() != request.mbid.strip().casefold():
            if not request.overwrite:
                raise AudioRevisionConflictError(
                    "专辑已绑定另一个 MusicBrainz release；如确需替换请显式 overwrite"
                )
        try:
            release = await self._gateway.detail_release(request.mbid)
        except Exception as exc:  # noqa: BLE001
            raise AudioScrapeUpstreamError("MusicBrainz 详情读取失败") from exc
        # 网络阶段不写库；仓储会再次检查 revision，失败零写入。
        return await self._store.apply_audio_musicbrainz(
            album_id,
            release,
            expected_revision=request.expected_revision,
            overwrite=request.overwrite,
        )

    async def _artist(self, artist_id: int) -> AudioArtistDetail:
        artist = await self._store.get_audio_artist(artist_id)
        if artist is None:
            raise AudioArtistNotFoundError("音频艺术家不存在")
        return artist

    async def _track(self, resource_id: int) -> AudioTrack:
        track = await self._store.get_audio_track(resource_id)
        if track is None:
            raise AudioTrackNotFoundError("音频曲目不存在")
        return track

    async def search_artists(
        self, artist_id: int, query: str | None = None
    ) -> AudioArtistScrapeSearchResult:
        artist = await self._artist(artist_id)
        text = (query or "").strip() or f'artist:"{_lucene_escape(artist.name)}"'
        try:
            candidates = await self._gateway.search_artists(text)
        except Exception as exc:  # noqa: BLE001
            raise AudioScrapeUpstreamError("MusicBrainz 艺术家搜索失败") from exc
        return AudioArtistScrapeSearchResult(
            items=[audio_artist_summary_from_draft(item) for item in candidates]
        )

    async def preview_artist(self, artist_id: int, mbid: str) -> AudioArtistScrapePreview:
        artist = await self._artist(artist_id)
        try:
            candidate = await self._gateway.detail_artist(mbid)
        except Exception as exc:  # noqa: BLE001
            raise AudioScrapeUpstreamError("MusicBrainz 艺术家详情读取失败") from exc
        return AudioArtistScrapePreview(
            artist=artist,
            candidate=audio_artist_detail_from_draft(candidate),
        )

    async def confirm_artist(
        self, artist_id: int, request: AudioArtistScrapeConfirmRequest
    ) -> AudioArtistDetail:
        artist = await self._artist(artist_id)
        target = request.mbid.strip().casefold()
        if artist.mbid and artist.mbid.casefold() != target and not request.overwrite:
            raise AudioRevisionConflictError("艺术家已绑定另一个 MusicBrainz artist")
        try:
            candidate = await self._gateway.detail_artist(request.mbid)
        except Exception as exc:  # noqa: BLE001
            raise AudioScrapeUpstreamError("MusicBrainz 艺术家详情读取失败") from exc
        return await self._store.apply_audio_artist_musicbrainz(
            artist_id, candidate, overwrite=request.overwrite
        )

    async def search_recordings(
        self, resource_id: int, query: str | None = None
    ) -> AudioRecordingScrapeSearchResult:
        track = await self._track(resource_id)
        text = (query or "").strip()
        if not text:
            query_parts = [f'recording:"{_lucene_escape(track.title)}"']
            artists = " ".join(
                _lucene_escape((item.credit or item.name).strip())
                for item in track.artists
                if (item.credit or item.name).strip()
            )
            if artists:
                query_parts.append(f'artist:"{artists}"')
            text = " AND ".join(query_parts)
        try:
            candidates = await self._gateway.search_recordings(text)
        except Exception as exc:  # noqa: BLE001
            raise AudioScrapeUpstreamError("MusicBrainz 录音搜索失败") from exc
        return AudioRecordingScrapeSearchResult(
            items=[audio_recording_summary_from_draft(item) for item in candidates]
        )

    async def preview_recording(
        self, resource_id: int, mbid: str
    ) -> AudioRecordingScrapePreview:
        track = await self._track(resource_id)
        try:
            candidate = await self._gateway.detail_recording(mbid)
        except Exception as exc:  # noqa: BLE001
            raise AudioScrapeUpstreamError("MusicBrainz 录音详情读取失败") from exc
        return AudioRecordingScrapePreview(
            track=track,
            candidate=audio_recording_detail_from_draft(candidate),
        )

    async def confirm_recording(
        self, resource_id: int, request: AudioRecordingScrapeConfirmRequest
    ) -> AudioTrack:
        track = await self._track(resource_id)
        target = request.mbid.strip().casefold()
        if (
            track.recording_mbid
            and track.recording_mbid.casefold() != target
            and not request.overwrite
        ):
            raise AudioRevisionConflictError("曲目已绑定另一个 MusicBrainz recording")
        try:
            candidate = await self._gateway.detail_recording(request.mbid)
        except Exception as exc:  # noqa: BLE001
            raise AudioScrapeUpstreamError("MusicBrainz 录音详情读取失败") from exc
        return await self._store.apply_audio_track_musicbrainz(
            resource_id, candidate, overwrite=request.overwrite
        )
