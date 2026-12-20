"""音频发行日时间线：YYYY / YYYY-MM / YYYY-MM-DD 分组、未知日期、keyset 分页。"""

from __future__ import annotations

import base64
import json
from typing import Any

from sqlalchemy import and_, case, func, or_, select

from app.library.domain.audio import AudioAlbum, AudioTimeline, AudioTimelineDay
from app.library.infrastructure.orm_audio import AudioAlbumRow
from app.library.infrastructure.repositories_audio_queries import (
    _album_artist_match,
    _visible_album_exists,
)

_TIMELINE_MAX_PAGE_SIZE = 100


def _encode_audio_cursor(release_date: str | None, album_id: int) -> str:
    payload = json.dumps(
        {"d": release_date, "i": int(album_id)},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return base64.urlsafe_b64encode(payload.encode("utf-8")).decode("ascii").rstrip("=")


def _decode_audio_cursor(cursor: str) -> tuple[str | None, int]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError("invalid audio timeline cursor") from exc
    if not isinstance(payload, dict):
        raise ValueError("invalid audio timeline cursor")
    release_date = payload.get("d")
    album_id = payload.get("i")
    if release_date is not None and not isinstance(release_date, str):
        raise ValueError("invalid audio timeline cursor")
    if not isinstance(album_id, int) or isinstance(album_id, bool) or album_id <= 0:
        raise ValueError("invalid audio timeline cursor")
    return release_date, album_id


class AudioTimelineRepositoryMixin:
    _session: Any

    async def audio_timeline(
        self,
        *,
        limit: int = 30,
        cursor: str | None = None,
        year: int | None = None,
        month: int | None = None,
        artist_id: int | None = None,
    ) -> AudioTimeline:
        if not 1 <= limit <= _TIMELINE_MAX_PAGE_SIZE:
            raise ValueError("invalid audio timeline page size")
        if month is not None and (year is None or not 1 <= month <= 12):
            raise ValueError("month requires year and must be between 1 and 12")
        if year is not None and not 1 <= year <= 9999:
            raise ValueError("invalid year")
        conditions: list[Any] = [_visible_album_exists(AudioAlbumRow.id)]
        if artist_id is not None:
            conditions.append(_album_artist_match(AudioAlbumRow.id, artist_id))
        if year is not None:
            conditions.append(
                func.substr(AudioAlbumRow.release_date, 1, 4) == f"{year:04d}"
            )
        if month is not None:
            conditions.append(
                func.substr(AudioAlbumRow.release_date, 6, 2) == f"{month:02d}"
            )

        total = int(
            (
                await self._session.execute(
                    select(func.count(AudioAlbumRow.id)).where(*conditions)
                )
            ).scalar_one()
        )
        page_conditions = list(conditions)
        if cursor is not None:
            cursor_date, cursor_id = _decode_audio_cursor(cursor)
            if cursor_date is None:
                page_conditions.append(
                    and_(
                        AudioAlbumRow.release_date.is_(None),
                        AudioAlbumRow.id < cursor_id,
                    )
                )
            else:
                page_conditions.append(
                    or_(
                        AudioAlbumRow.release_date.is_(None),
                        AudioAlbumRow.release_date < cursor_date,
                        and_(
                            AudioAlbumRow.release_date == cursor_date,
                            AudioAlbumRow.id < cursor_id,
                        ),
                    )
                )

        release_order = case((AudioAlbumRow.release_date.is_(None), 1), else_=0)
        rows = list(
            (
                await self._session.execute(
                    select(AudioAlbumRow)
                    .where(*page_conditions)
                    .order_by(
                        release_order,
                        AudioAlbumRow.release_date.desc(),
                        AudioAlbumRow.id.desc(),
                    )
                    .limit(limit + 1)
                )
            ).scalars().all()
        )
        has_more = len(rows) > limit
        page_rows = rows[:limit]
        next_cursor = (
            _encode_audio_cursor(page_rows[-1].release_date, page_rows[-1].id)
            if has_more and page_rows
            else None
        )
        summaries = await self._audio_attach_albums(page_rows)
        days: dict[str, list[AudioAlbum]] = {}
        unknown: list[AudioAlbum] = []
        for summary in summaries:
            if summary.release_date is None:
                unknown.append(summary)
            else:
                days.setdefault(summary.release_date, []).append(summary)
        return AudioTimeline(
            days=[
                AudioTimelineDay(date=date, count=len(albums), albums=albums)
                for date, albums in days.items()
            ],
            unknown_count=len(unknown),
            unknown_albums=unknown,
            total=total,
            has_more=has_more,
            next_cursor=next_cursor,
        )
