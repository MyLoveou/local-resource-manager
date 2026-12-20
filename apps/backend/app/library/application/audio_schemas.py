"""音频组织/刮削的请求与响应契约。"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from app.library.domain.audio import AudioAlbumDetail
from app.library.domain.audio_scrape import AudioReleaseDraft
from app.shared.models import ApiModel, StrictApiModel


class AudioOrganizeResult(ApiModel):
    """把已有 audio 资源按本地标签补建到音乐专辑/艺术家（仅处理尚无曲目行的资源）。"""

    scanned: int = 0
    organized: int = 0
    skipped: int = 0


class AudioScrapeSearchRequest(StrictApiModel):
    query: str | None = Field(default=None, max_length=500)


class AudioScrapeCandidate(ApiModel):
    mbid: str
    title: str
    artist_credit: str = ""
    release_date: str | None = None
    release_group_mbid: str | None = None
    score: float | None = None


class AudioScrapeSearchResult(ApiModel):
    items: list[AudioScrapeCandidate] = Field(default_factory=list)


class AudioScrapePreviewRequest(StrictApiModel):
    mbid: str = Field(min_length=1, max_length=64)


class AudioScrapeArtist(ApiModel):
    mbid: str | None = None
    name: str
    sort_name: str | None = None
    credit: str | None = None


class AudioScrapeReleaseTrack(ApiModel):
    title: str
    disc_number: int | None = None
    track_number: int | None = None
    recording_mbid: str | None = None
    artists: list[AudioScrapeArtist] = Field(default_factory=list)


class AudioScrapeRelease(ApiModel):
    mbid: str
    title: str
    release_date: str | None = None
    release_group_mbid: str | None = None
    artist_credit: str = ""
    artists: list[AudioScrapeArtist] = Field(default_factory=list)
    tracks: list[AudioScrapeReleaseTrack] = Field(default_factory=list)


class AudioScrapeTrackMapping(ApiModel):
    """本地 resource 到候选 tracks 下标；未唯一匹配时不写入该曲。"""

    resource_id: int
    matched: bool = False
    match_by: Literal["disc_track", "title"] | None = None
    candidate_index: int | None = None


class AudioScrapePreview(ApiModel):
    album: AudioAlbumDetail
    release: AudioScrapeRelease
    mappings: list[AudioScrapeTrackMapping] = Field(default_factory=list)
    expected_revision: int


class AudioScrapeConfirmRequest(StrictApiModel):
    mbid: str = Field(min_length=1, max_length=64)
    expected_revision: int = Field(ge=1)
    confirmed: Literal[True]
    overwrite: bool = False


def _scrape_artist(credit) -> AudioScrapeArtist:
    return AudioScrapeArtist(
        mbid=credit.mbid,
        name=credit.name,
        sort_name=credit.sort_name,
        credit=credit.credit,
    )


def audio_scrape_release_from_draft(draft: AudioReleaseDraft) -> AudioScrapeRelease:
    artists = [_scrape_artist(credit) for credit in draft.artists]
    return AudioScrapeRelease(
        mbid=draft.mbid,
        title=draft.title,
        release_date=draft.release_date,
        release_group_mbid=draft.release_group_mbid,
        artist_credit=draft.artist_credit,
        artists=artists,
        tracks=[
            AudioScrapeReleaseTrack(
                title=track.title,
                disc_number=track.disc_number,
                track_number=track.track_number,
                recording_mbid=track.recording_mbid,
                artists=[_scrape_artist(credit) for credit in track.artists],
            )
            for track in draft.tracks
        ],
    )
