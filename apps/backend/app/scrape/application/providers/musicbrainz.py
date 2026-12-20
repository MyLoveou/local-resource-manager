"""MusicBrainz release 检索/详情。只发只读请求；确认写入由音频模块负责。"""

from __future__ import annotations

import asyncio
import os
import re
import time
from typing import Any

import httpx

from app.library.application.audio_tags import normalize_partial_date
from app.library.domain.audio_scrape import (
    AudioArtistDetailDraft,
    AudioArtistDraft,
    AudioArtistSummaryDraft,
    AudioRecordingDetailDraft,
    AudioRecordingSummaryDraft,
    AudioReleaseDraft,
    AudioReleaseSummaryDraft,
    AudioTrackDraft,
)
from app.library.domain.models import WorkCatalog
from app.scrape.application.http_defaults import http_timeout
from app.scrape.application.providers.base import MetadataProvider, ScrapeDetail, SearchHit
from app.scrape.application.providers.musicbrainz_metadata import (
    parse_artist_detail_payload,
    parse_artist_search_payload,
    parse_recording_detail_payload,
    parse_recording_search_payload,
)

API_ROOT = "https://musicbrainz.org/ws/2"
DEFAULT_USER_AGENT = (
    "LocalResourceManager/1.0 (local library audio metadata; "
    "configure contact via MUSICBRAINZ_USER_AGENT)"
)
_MBID = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
_SEARCH_INCLUDE = "recordings+artist-credits+release-groups"


class MusicBrainzRateLimiter:
    """进程级最小请求间隔；先占时间槽再睡，单事件循环内并发不会抢到同一槽。"""

    def __init__(self, interval_seconds: float = 1.0) -> None:
        if interval_seconds < 0:
            raise ValueError("interval_seconds must be non-negative")
        self.interval_seconds = float(interval_seconds)
        self._next_allowed = 0.0

    async def wait(self) -> None:
        interval = self.interval_seconds
        if interval <= 0:
            return
        now = time.monotonic()
        slot = max(now, self._next_allowed)
        self._next_allowed = slot + interval
        delay = slot - now
        if delay > 0:
            await asyncio.sleep(delay)


_GLOBAL_LIMITER = MusicBrainzRateLimiter(1.0)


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


def _positive_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    match = re.match(r"^\s*(\d+)", str(value or ""))
    if match is None:
        return None
    parsed = int(match.group(1))
    return parsed if parsed > 0 else None


def _score(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _mbid_message(value: Any) -> str | None:
    candidate = _text(value)
    return candidate if _MBID.fullmatch(candidate) else None


def _dedupe_artists(artists: list[AudioArtistDraft]) -> tuple[AudioArtistDraft, ...]:
    seen: set[str] = set()
    result: list[AudioArtistDraft] = []
    for artist in artists:
        key = f"mbid:{artist.mbid.casefold()}" if artist.mbid else f"name:{artist.name.casefold()}"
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
        credit = _text(entry.get("name")) or canonical
        if not canonical:
            continue
        result.append(
            AudioArtistDraft(
                mbid=_mbid_message(_get(artist, "id")),
                name=canonical,
                sort_name=_text(_get(artist, "sort-name", "sort_name")) or None,
                credit=credit or canonical,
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
            # joinphrase 的尾随空格是拼写的一部分（如 " feat. "），不能折叠掉。
            joinphrase = str(entry.get("joinphrase") or "").replace("\x00", "")
            parts.append(name + joinphrase)
    if parts:
        return "".join(parts).strip()
    return ", ".join(artist.name for artist in artists)


def _candidate_from_release(row: dict[str, Any]) -> AudioReleaseSummaryDraft | None:
    mbid = _mbid_message(row.get("id"))
    title = _text(row.get("title"))
    if mbid is None or not title:
        return None
    artists = _parse_artists(_get(row, "artist-credit", "artist_credit"))
    return AudioReleaseSummaryDraft(
        mbid=mbid,
        title=title,
        artist_credit=_credit_text(_get(row, "artist-credit", "artist_credit"), artists),
        release_date=normalize_partial_date(_get(row, "date", "release-date", "release_date")),
        release_group_mbid=_mbid_message(_get(_get(row, "release-group", default={}), "id")),
        score=_score(row.get("score")),
    )


class MusicBrainzProvider(MetadataProvider):
    def __init__(
        self,
        client: httpx.AsyncClient | None = None,
        *,
        limiter: MusicBrainzRateLimiter | None = None,
        request_interval: float | None = None,
        user_agent: str | None = None,
    ) -> None:
        if request_interval is not None and request_interval < 1:
            raise ValueError("MusicBrainz request_interval must be at least 1 second")
        self._client = client
        if limiter is not None:
            self._limiter = limiter
        elif request_interval is not None:
            self._limiter = MusicBrainzRateLimiter(request_interval)
        else:
            self._limiter = _GLOBAL_LIMITER
        ua = _text(user_agent or os.getenv("MUSICBRAINZ_USER_AGENT") or DEFAULT_USER_AGENT)
        if not ua:
            raise ValueError("MusicBrainz User-Agent must not be blank")
        self._headers = {"User-Agent": ua, "Accept": "application/json"}

    async def _get_json(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        await self._limiter.wait()
        own = self._client is None
        client = self._client or httpx.AsyncClient(timeout=http_timeout())
        try:
            response = await client.get(
                f"{API_ROOT}/{path.lstrip('/')}",
                params={"fmt": "json", **params},
                headers=self._headers,
            )
            response.raise_for_status()
            try:
                payload = response.json()
            except ValueError as exc:
                raise RuntimeError("MusicBrainz 返回了非 JSON 响应") from exc
            if not isinstance(payload, dict):
                raise RuntimeError("MusicBrainz 响应结构无效")
            return payload
        finally:
            if own:
                await client.aclose()

    async def search_releases(self, query: str) -> list[AudioReleaseSummaryDraft]:
        text = _text(query)
        if not text:
            return []
        payload = await self._get_json(
            "release", {"query": text, "limit": 10, "offset": 0}
        )
        rows = _list(payload.get("release-list") or payload.get("releases"))
        candidates: list[AudioReleaseSummaryDraft] = []
        for row in rows:
            if isinstance(row, dict):
                candidate = _candidate_from_release(row)
                if candidate is not None:
                    candidates.append(candidate)
        return candidates

    async def search(self, query: str) -> list[SearchHit]:
        candidates = await self.search_releases(query)
        hits: list[SearchHit] = []
        for candidate in candidates:
            suffix = candidate.artist_credit or ""
            if candidate.release_date:
                suffix = f"{suffix} · {candidate.release_date}" if suffix else candidate.release_date
            hits.append(
                SearchHit(
                    title=f"{candidate.title} — {suffix}" if suffix else candidate.title,
                    key=f"musicbrainz:{candidate.mbid}",
                    source="musicbrainz",
                    relevance=(candidate.score / 100.0) if candidate.score is not None else None,
                )
            )
        return hits

    async def search_artists(self, query: str) -> list[AudioArtistSummaryDraft]:
        text = _text(query)
        if not text:
            return []
        payload = await self._get_json(
            "artist", {"query": text, "limit": 10, "offset": 0}
        )
        return parse_artist_search_payload(payload)

    async def detail_artist(self, key: str) -> AudioArtistDetailDraft:
        mbid = self._clean_key(key)
        payload = await self._get_json(f"artist/{mbid}", {"inc": "aliases"})
        artist = parse_artist_detail_payload(payload)
        if artist.mbid != mbid:
            raise RuntimeError("MusicBrainz artist 响应 MBID 与请求不一致")
        return artist

    async def search_recordings(self, query: str) -> list[AudioRecordingSummaryDraft]:
        text = _text(query)
        if not text:
            return []
        payload = await self._get_json(
            "recording", {"query": text, "limit": 10, "offset": 0}
        )
        return parse_recording_search_payload(payload)

    async def detail_recording(self, key: str) -> AudioRecordingDetailDraft:
        mbid = self._clean_key(key)
        payload = await self._get_json(
            f"recording/{mbid}", {"inc": "artist-credits+releases"}
        )
        recording = parse_recording_detail_payload(payload)
        if recording.mbid != mbid:
            raise RuntimeError("MusicBrainz recording 响应 MBID 与请求不一致")
        return recording

    @staticmethod
    def _clean_key(key: str) -> str:
        prefix, separator, rest = (key or "").strip().partition(":")
        mbid = _mbid_message(rest if separator and prefix.casefold() == "musicbrainz" else key)
        if mbid is None:
            raise ValueError("无效 MusicBrainz MBID")
        return mbid.casefold()

    @classmethod
    def parse_detail_payload(cls, payload: dict[str, Any]) -> AudioReleaseDraft:
        mbid = _mbid_message(payload.get("id"))
        title = _text(payload.get("title"))
        if mbid is None or not title:
            raise RuntimeError("MusicBrainz release 缺少 id/title")
        raw_credit = _get(payload, "artist-credit", "artist_credit")
        album_artists = _parse_artists(raw_credit)
        release_group = _get(payload, "release-group", "release_group", default={})
        tracks: list[AudioTrackDraft] = []
        media = _list(payload.get("media") or payload.get("medium-list"))
        for medium_index, medium in enumerate(media):
            if not isinstance(medium, dict):
                continue
            disc_number = _positive_int(medium.get("position")) or medium_index + 1
            raw_tracks = _list(
                medium.get("tracks")
                or medium.get("track-list")
                or medium.get("track")
            )
            for track_index, raw_track in enumerate(raw_tracks):
                if not isinstance(raw_track, dict):
                    continue
                recording = _get(raw_track, "recording", default={})
                track_title = _text(raw_track.get("title")) or _text(recording.get("title"))
                if not track_title:
                    continue
                raw_track_credit = _get(raw_track, "artist-credit", "artist_credit")
                if not raw_track_credit:
                    raw_track_credit = _get(recording, "artist-credit", "artist_credit")
                track_artists = _parse_artists(raw_track_credit) or album_artists
                track_number = _positive_int(raw_track.get("position")) or _positive_int(
                    raw_track.get("number")
                ) or track_index + 1
                tracks.append(
                    AudioTrackDraft(
                        title=track_title,
                        disc_number=disc_number,
                        track_number=track_number,
                        recording_mbid=_mbid_message(_get(recording, "id")),
                        artists=track_artists,
                    )
                )
        return AudioReleaseDraft(
            mbid=mbid.casefold(),
            title=title,
            release_date=normalize_partial_date(_get(payload, "date", "release-date", "release_date")),
            release_group_mbid=_mbid_message(_get(release_group, "id")),
            artists=album_artists,
            tracks=tuple(tracks),
            artist_credit=_credit_text(raw_credit, album_artists),
        )

    async def detail_release(self, key: str) -> AudioReleaseDraft:
        mbid = self._clean_key(key)
        payload = await self._get_json(f"release/{mbid}", {"inc": _SEARCH_INCLUDE})
        release = self.parse_detail_payload(payload)
        if release.mbid != mbid:
            # 测试替身或异常响应不应把另一个 release 写进来。
            raise RuntimeError("MusicBrainz release 响应 MBID 与请求不一致")
        return release

    async def detail(self, key: str) -> ScrapeDetail:
        release = await self.detail_release(key)
        catalog = WorkCatalog(
            original_title=release.title,
            name_cn=release.title,
            date=release.release_date,
            infobox=[{"key": "Artist", "value": release.artist_credit}] if release.artist_credit else [],
            source="musicbrainz",
            source_id=release.mbid,
        )
        return ScrapeDetail(
            title=release.title,
            synopsis=None,
            tags=[],
            catalog=catalog,
            source_ref=f"musicbrainz:{release.mbid}",
        )
