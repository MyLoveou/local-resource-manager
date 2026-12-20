"""音频组织/刮削的请求与响应契约。"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from app.library.domain.audio import AudioAlbumDetail, AudioArtistDetail, AudioTrack
from app.library.domain.audio_scrape import (
    AudioArtistDetailDraft,
    AudioArtistSummaryDraft,
    AudioRecordingDetailDraft,
    AudioRecordingSummaryDraft,
    AudioReleaseDraft,
)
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


class AudioImageSetRequest(StrictApiModel):
    path: str = Field(min_length=1, max_length=4096)


class AudioArtistScrapeCandidate(ApiModel):
    mbid: str
    name: str
    type: str | None = None
    country: str | None = None
    disambiguation: str | None = None
    score: float | None = None


class AudioArtistScrapeSearchResult(ApiModel):
    items: list[AudioArtistScrapeCandidate] = Field(default_factory=list)


class AudioArtistScrapeDetail(ApiModel):
    mbid: str
    name: str
    sort_name: str | None = None
    type: str | None = None
    country: str | None = None
    disambiguation: str | None = None
    aliases: list[str] = Field(default_factory=list)


class AudioArtistScrapePreview(ApiModel):
    artist: AudioArtistDetail
    candidate: AudioArtistScrapeDetail


class AudioArtistScrapeConfirmRequest(StrictApiModel):
    mbid: str = Field(min_length=1, max_length=64)
    confirmed: Literal[True]
    overwrite: bool = False


class AudioRecordingScrapeCandidate(ApiModel):
    mbid: str
    title: str
    artist_credit: str = ""
    release_title: str | None = None
    release_date: str | None = None
    score: float | None = None


class AudioRecordingScrapeSearchResult(ApiModel):
    items: list[AudioRecordingScrapeCandidate] = Field(default_factory=list)


class AudioRecordingRelease(ApiModel):
    mbid: str | None = None
    title: str
    release_date: str | None = None


class AudioRecordingScrapeDetail(ApiModel):
    mbid: str
    title: str
    artist_credit: str = ""
    artists: list[AudioScrapeArtist] = Field(default_factory=list)
    releases: list[AudioRecordingRelease] = Field(default_factory=list)
    disc_number: int | None = None
    track_number: int | None = None


class AudioRecordingScrapePreview(ApiModel):
    track: AudioTrack
    candidate: AudioRecordingScrapeDetail


class AudioRecordingScrapeConfirmRequest(StrictApiModel):
    mbid: str = Field(min_length=1, max_length=64)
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


def audio_artist_summary_from_draft(
    draft: AudioArtistSummaryDraft,
) -> AudioArtistScrapeCandidate:
    return AudioArtistScrapeCandidate(
        mbid=draft.mbid,
        name=draft.name,
        type=draft.type,
        country=draft.country,
        disambiguation=draft.disambiguation,
        score=draft.score,
    )


def audio_artist_detail_from_draft(
    draft: AudioArtistDetailDraft,
) -> AudioArtistScrapeDetail:
    return AudioArtistScrapeDetail(
        mbid=draft.mbid,
        name=draft.name,
        sort_name=draft.sort_name,
        type=draft.type,
        country=draft.country,
        disambiguation=draft.disambiguation,
        aliases=list(draft.aliases),
    )


def audio_recording_summary_from_draft(
    draft: AudioRecordingSummaryDraft,
) -> AudioRecordingScrapeCandidate:
    return AudioRecordingScrapeCandidate(
        mbid=draft.mbid,
        title=draft.title,
        artist_credit=draft.artist_credit,
        release_title=draft.release_title,
        release_date=draft.release_date,
        score=draft.score,
    )


def audio_recording_detail_from_draft(
    draft: AudioRecordingDetailDraft,
) -> AudioRecordingScrapeDetail:
    return AudioRecordingScrapeDetail(
        mbid=draft.mbid,
        title=draft.title,
        artist_credit=draft.artist_credit,
        artists=[_scrape_artist(artist) for artist in draft.artists],
        releases=[
            AudioRecordingRelease(
                mbid=release.mbid,
                title=release.title,
                release_date=release.release_date,
            )
            for release in draft.releases
        ],
        disc_number=draft.disc_number,
        track_number=draft.track_number,
    )
