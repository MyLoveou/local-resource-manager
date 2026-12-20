"""音频文件标签的纯函数归一：导入与 MusicBrainz 共用同一套日期/曲号规则。"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date as calendar_date
from typing import Any

_DATE_PREFIX = re.compile(r"^\s*(\d{4})(?:[-/.](\d{1,2}))?(?:[-/.](\d{1,2}))?")
_LEADING_INT = re.compile(r"^\s*(\d+)(?:\s*/\s*\d+)?")


@dataclass(frozen=True)
class AudioTags:
    title: str | None = None
    artist: str | None = None
    album_artist: str | None = None
    album: str | None = None
    track_number: int | None = None
    disc_number: int | None = None
    date: str | None = None


def _clean_text(value: Any, *, limit: int = 500) -> str | None:
    if isinstance(value, (list, tuple)):
        value = next((item for item in value if str(item).strip()), None)
    if value is None:
        return None
    text = " ".join(str(value).replace("\x00", "").split()).strip()
    return text[:limit] or None


def _positive_int(value: Any) -> int | None:
    text = _clean_text(value, limit=32)
    if text is None:
        return None
    match = _LEADING_INT.match(text)
    if match is None:
        return None
    number = int(match.group(1))
    return number if number > 0 else None


def normalize_partial_date(raw: Any) -> str | None:
    """仅保留 YYYY / YYYY-MM / YYYY-MM-DD；非法值不猜测。"""

    text = _clean_text(raw, limit=64)
    if text is None:
        return None
    match = _DATE_PREFIX.match(text)
    if match is None:
        return None
    year = int(match.group(1))
    if not 1 <= year <= 9999:
        return None
    month_text, day_text = match.group(2), match.group(3)
    if month_text is None:
        return f"{year:04d}"
    month = int(month_text)
    if not 1 <= month <= 12:
        return None
    if day_text is None:
        return f"{year:04d}-{month:02d}"
    day = int(day_text)
    try:
        calendar_date(year, month, day)
    except ValueError:
        # MB 偶尔使用 2024-05-??；非法日不丢有效月。
        return f"{year:04d}-{month:02d}"
    return f"{year:04d}-{month:02d}-{day:02d}"


def _normalized_tags(tags: Mapping[str, Any] | None) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in (tags or {}).items():
        normalized = re.sub(r"[^a-z0-9]", "", str(key).casefold())
        if normalized:
            result[normalized] = value
    return result


def _pick(tags: Mapping[str, Any], *keys: str) -> Any:
    for key in keys:
        value = tags.get(key)
        if _clean_text(value) is not None:
            return value
    return None


def extract_audio_tags(tags: Mapping[str, Any] | None) -> AudioTags:
    """读取 ffprobe 的 format/stream tags；无法判定或缺失的字段为 None。"""

    normalized = _normalized_tags(tags)
    return AudioTags(
        title=_clean_text(_pick(normalized, "title")),
        artist=_clean_text(_pick(normalized, "artist")),
        album_artist=_clean_text(_pick(normalized, "albumartist")),
        album=_clean_text(_pick(normalized, "album", "albumtitle")),
        track_number=_positive_int(_pick(normalized, "track", "tracknumber")),
        disc_number=_positive_int(_pick(normalized, "disc", "discnumber", "disk", "disknumber")),
        date=normalize_partial_date(_pick(normalized, "date", "year")),
    )
