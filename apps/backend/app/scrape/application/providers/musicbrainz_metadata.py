"""MusicBrainz artist / recording 载荷解析（纯函数，供 provider 与 MockTransport 测试）。"""

from __future__ import annotations

import re
from typing import Any

from app.library.application.audio_tags import normalize_partial_date
from app.library.domain.audio_scrape import (
    AudioArtistDetailDraft,
    AudioArtistDraft,
    AudioArtistSummaryDraft,
    AudioRecordingDetailDraft,
    AudioRecordingReleaseDraft,
    AudioRecordingSummaryDraft,
)

_MBID = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


def _get(value: Any, *keys: str, default: Any = None) -> Any:
    if not isinstance(value, dict):
        return default
    for key in keys:
        if key in value and value[key] is not None:
            return value[key]
    return default


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _text(value: Any) -> str:
    return " ".join(str(value or "").replace("\x00", "").split()).strip()


def _mbid(value: Any) -> str | None:
    text = _text(value)
    return text if _MBID.fullmatch(text) else None


def _score(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _positive_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    match = re.match(r"^\s*(\d+)", str(value or ""))
    if match is None:
        return None
    number = int(match.group(1))
    return number if number > 0 else None


def _dedupe_artists(artists: list[AudioArtistDraft]) -> tuple[AudioArtistDraft, ...]:
    seen: set[str] = set()
    result: list[AudioArtistDraft] = []
    for artist in artists:
        key = f"mbid:{artist.mbid}" if artist.mbid else f"name:{artist.name.casefold()}"
        if key in seen:
            continue
        seen.add(key)
        result.append(artist)
    return tuple(result)


def _parse_artists(raw: Any) -> tuple[AudioArtistDraft, ...]:
    result: list[AudioArtistDraft] = []
    for entry in _list(raw):
        if not isinstance(entry, dict):
            continue
        artist = _get(entry, "artist", default={})
        canonical = _text(_get(artist, "name", default=entry.get("name")))
        if not canonical:
            continue
        result.append(
            AudioArtistDraft(
                mbid=_mbid(_get(artist, "id")),
                name=canonical,
                sort_name=_text(_get(artist, "sort-name", "sort_name")) or None,
                credit=_text(entry.get("name")) or canonical,
            )
        )
    return _dedupe_artists(result)


def _credit_text(raw: Any, artists: tuple[AudioArtistDraft, ...]) -> str:
    parts: list[str] = []
    for entry in _list(raw):
        if not isinstance(entry, dict):
            continue
        name = _text(entry.get("name")) or _text(
            _get(_get(entry, "artist", default={}), "name")
        )
        if name:
            joinphrase = str(entry.get("joinphrase") or "").replace("\x00", "")
            parts.append(name + joinphrase)
    return "".join(parts).strip() if parts else ", ".join(a.name for a in artists)


def parse_artist_search_payload(payload: dict[str, Any]) -> list[AudioArtistSummaryDraft]:
    items: list[AudioArtistSummaryDraft] = []
    for row in _list(payload.get("artist-list") or payload.get("artists")):
        if not isinstance(row, dict):
            continue
        mbid = _mbid(row.get("id"))
        name = _text(row.get("name"))
        if mbid is None or not name:
            continue
        items.append(
            AudioArtistSummaryDraft(
                mbid=mbid.casefold(),
                name=name,
                type=_text(row.get("type")) or None,
                country=_text(row.get("country")) or None,
                disambiguation=_text(row.get("disambiguation")) or None,
                score=_score(row.get("score")),
            )
        )
    return items


def parse_artist_detail_payload(payload: dict[str, Any]) -> AudioArtistDetailDraft:
    mbid = _mbid(payload.get("id"))
    name = _text(payload.get("name"))
    if mbid is None or not name:
        raise RuntimeError("MusicBrainz artist 缺少 id/name")
    aliases: list[str] = []
    seen = {name.casefold()}
    for row in _list(payload.get("aliases")):
        if not isinstance(row, dict):
            continue
        alias = _text(row.get("name") or row.get("alias"))
        if not alias or alias.casefold() in seen:
            continue
        seen.add(alias.casefold())
        aliases.append(alias)
    return AudioArtistDetailDraft(
        mbid=mbid.casefold(),
        name=name,
        sort_name=_text(payload.get("sort-name")) or None,
        type=_text(payload.get("type")) or None,
        country=_text(payload.get("country")) or None,
        disambiguation=_text(payload.get("disambiguation")) or None,
        aliases=tuple(aliases[:20]),
    )


def parse_recording_search_payload(
    payload: dict[str, Any],
) -> list[AudioRecordingSummaryDraft]:
    items: list[AudioRecordingSummaryDraft] = []
    for row in _list(payload.get("recording-list") or payload.get("recordings")):
        if not isinstance(row, dict):
            continue
        mbid = _mbid(row.get("id"))
        title = _text(row.get("title"))
        if mbid is None or not title:
            continue
        raw_credit = _get(row, "artist-credit", "artist_credit")
        artists = _parse_artists(raw_credit)
        releases = _list(_get(row, "release-list", "releases"))
        first = next((release for release in releases if isinstance(release, dict)), {})
        items.append(
            AudioRecordingSummaryDraft(
                mbid=mbid.casefold(),
                title=title,
                artist_credit=_credit_text(raw_credit, artists),
                release_title=_text(first.get("title")) or None,
                release_date=normalize_partial_date(
                    _get(first, "date", "release-date", "release_date")
                ),
                score=_score(row.get("score")),
            )
        )
    return items


def _release_track_position(
    releases: list[Any], recording_mbid: str
) -> tuple[int | None, int | None]:
    for release in releases:
        if not isinstance(release, dict):
            continue
        media = _list(release.get("media") or release.get("medium-list"))
        for medium_index, medium in enumerate(media):
            if not isinstance(medium, dict):
                continue
            disc = _positive_int(medium.get("position")) or medium_index + 1
            tracks = _list(
                medium.get("tracks") or medium.get("track-list") or medium.get("track")
            )
            for track_index, track in enumerate(tracks):
                if not isinstance(track, dict):
                    continue
                recording = _get(track, "recording", default={})
                if _mbid(recording.get("id")) != recording_mbid:
                    continue
                number = (
                    _positive_int(track.get("position"))
                    or _positive_int(track.get("number"))
                    or track_index + 1
                )
                return disc, number
    return None, None


def parse_recording_detail_payload(payload: dict[str, Any]) -> AudioRecordingDetailDraft:
    mbid = _mbid(payload.get("id"))
    title = _text(payload.get("title"))
    if mbid is None or not title:
        raise RuntimeError("MusicBrainz recording 缺少 id/title")
    raw_credit = _get(payload, "artist-credit", "artist_credit")
    artists = _parse_artists(raw_credit)
    raw_releases = _list(payload.get("releases") or payload.get("release-list"))
    releases: list[AudioRecordingReleaseDraft] = []
    for row in raw_releases[:50]:
        if not isinstance(row, dict):
            continue
        release_title = _text(row.get("title"))
        if not release_title:
            continue
        releases.append(
            AudioRecordingReleaseDraft(
                mbid=_mbid(row.get("id")),
                title=release_title,
                release_date=normalize_partial_date(
                    _get(row, "date", "release-date", "release_date")
                ),
            )
        )
    disc, number = _release_track_position(raw_releases, mbid.casefold())
    return AudioRecordingDetailDraft(
        mbid=mbid.casefold(),
        title=title,
        artist_credit=_credit_text(raw_credit, artists),
        artists=artists,
        releases=tuple(releases),
        disc_number=disc,
        track_number=number,
    )
