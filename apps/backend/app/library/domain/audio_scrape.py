"""音频刮削的规范化值对象：MusicBrainz provider 与写入事务之间的边界。"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field


@dataclass(frozen=True)
class AudioReleaseSummaryDraft:
    mbid: str
    title: str
    artist_credit: str = ""
    release_date: str | None = None
    release_group_mbid: str | None = None
    score: float | None = None


@dataclass(frozen=True)
class AudioArtistDraft:
    mbid: str | None
    name: str
    sort_name: str | None = None
    credit: str | None = None


@dataclass(frozen=True)
class AudioTrackDraft:
    title: str
    disc_number: int | None = None
    track_number: int | None = None
    recording_mbid: str | None = None
    artists: tuple[AudioArtistDraft, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class AudioReleaseDraft:
    mbid: str
    title: str
    release_date: str | None = None
    release_group_mbid: str | None = None
    artist_credit: str = ""
    artists: tuple[AudioArtistDraft, ...] = field(default_factory=tuple)
    tracks: tuple[AudioTrackDraft, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class AudioArtistSummaryDraft:
    mbid: str
    name: str
    type: str | None = None
    country: str | None = None
    disambiguation: str | None = None
    score: float | None = None


@dataclass(frozen=True)
class AudioArtistDetailDraft:
    mbid: str
    name: str
    sort_name: str | None = None
    type: str | None = None
    country: str | None = None
    disambiguation: str | None = None
    aliases: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class AudioRecordingReleaseDraft:
    mbid: str | None
    title: str
    release_date: str | None = None


@dataclass(frozen=True)
class AudioRecordingSummaryDraft:
    mbid: str
    title: str
    artist_credit: str = ""
    release_title: str | None = None
    release_date: str | None = None
    score: float | None = None


@dataclass(frozen=True)
class AudioRecordingDetailDraft:
    mbid: str
    title: str
    artist_credit: str = ""
    artists: tuple[AudioArtistDraft, ...] = field(default_factory=tuple)
    releases: tuple[AudioRecordingReleaseDraft, ...] = field(default_factory=tuple)
    disc_number: int | None = None
    track_number: int | None = None


@dataclass(frozen=True)
class LocalAudioTrackKey:
    resource_id: int
    title: str
    disc_number: int | None
    track_number: int | None


def _title_key(value: str) -> str:
    return " ".join(value.split()).casefold()


def match_audio_tracks(
    local_tracks: Sequence[LocalAudioTrackKey],
    remote_tracks: Sequence[AudioTrackDraft],
) -> dict[int, tuple[int, str]]:
    """保守匹配：先唯一 disc/track，再唯一同名标题；歧义留给人工，不猜。"""

    remaining_local = set(range(len(local_tracks)))
    matches: dict[int, tuple[int, str]] = {}
    remote_matched: set[int] = set()

    for remote_index, remote in enumerate(remote_tracks):
        if remote.disc_number is None or remote.track_number is None:
            continue
        candidates = [
            index
            for index in remaining_local
            if local_tracks[index].disc_number == remote.disc_number
            and local_tracks[index].track_number == remote.track_number
        ]
        if len(candidates) == 1:
            local_index = candidates[0]
            matches[local_tracks[local_index].resource_id] = (remote_index, "disc_track")
            remaining_local.remove(local_index)
            remote_matched.add(remote_index)

    for remote_index, remote in enumerate(remote_tracks):
        if remote_index in remote_matched:
            continue
        title = _title_key(remote.title)
        if not title:
            continue
        candidates = [
            index
            for index in remaining_local
            if _title_key(local_tracks[index].title) == title
        ]
        if len(candidates) != 1:
            continue
        local_index = candidates[0]
        matches[local_tracks[local_index].resource_id] = (remote_index, "title")
        remaining_local.remove(local_index)
        remote_matched.add(remote_index)

    return matches
