"""Timeline read side of the resource repository (single-type photo/map tiles)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.library.domain.media_types import FILE_ROLE_PRIMARY, FILE_ROLE_THUMBNAIL
from app.library.domain.models import ResourceStatus, ResourceType
from app.library.infrastructure.media_paths import file_content_url as _file_content_url
from app.library.infrastructure.orm import FileRow, ResourceRow
from app.library.infrastructure.resource_query import (
    filter_resources,
    has_taken_date,
)


def _timeline_row_to_tile(row) -> dict[str, Any]:
    """Map one timeline join row to the PhotoTile payload."""
    (
        rid,
        title,
        resource_type,
        file_id,
        taken_at,
        lat,
        lng,
        width,
        height,
        duration,
        thumb_id,
    ) = row
    content_id = thumb_id if thumb_id is not None else file_id
    return {
        "id": int(rid),
        "title": title or "",
        "kind": "video" if resource_type == ResourceType.VIDEO.value else "image",
        "width": int(width) if width is not None else None,
        "height": int(height) if height is not None else None,
        "duration": float(duration) if duration is not None else None,
        "taken_at": taken_at,
        "lat": float(lat) if lat is not None else None,
        "lng": float(lng) if lng is not None else None,
        "thumbnail_path": _file_content_url(int(rid), int(content_id)),
    }


class TimelineReadMixin:
    """Timeline/map tile queries shared by the resource repository."""

    _session: AsyncSession

    async def timeline_photos(
        self,
        *,
        include_all: bool,
        type_: ResourceType,
        year: int | None,
        month: int | None,
        category_ids: list[int] | None,
        tag_ids: list[int] | None,
        exclude_category_ids: list[int] | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        include_untimed: bool = False,
        map_visible: bool | None = None,
        map_only: bool = False,
        character_ids: list[int] | None = None,
        person_ids: list[int] | None = None,
        min_lat: float | None = None,
        max_lat: float | None = None,
        min_lng: float | None = None,
        max_lng: float | None = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
        """Single-type timeline tiles; unknown time optional."""
        join, primary = self._timeline_join_select(
            include_all=include_all,
            type_=type_,
            category_ids=category_ids,
            exclude_category_ids=exclude_category_ids,
            tag_ids=tag_ids,
            map_visible=map_visible,
            map_only=map_only,
            character_ids=character_ids,
            person_ids=person_ids,
            min_lat=min_lat,
            max_lat=max_lat,
            min_lng=min_lng,
            max_lng=max_lng,
        )

        dated_stmt = (
            join.where(primary.exif_taken_at.is_not(None))
            .order_by(desc(primary.exif_taken_at), desc(ResourceRow.id))
        )
        dated_stmt = self._apply_timeline_date_filters(
            dated_stmt,
            primary,
            year=year,
            month=month,
            date_from=date_from,
            date_to=date_to,
        )
        dated_rows = (await self._session.execute(dated_stmt)).all()

        days_map: dict[str, list[dict[str, Any]]] = {}
        for row in dated_rows:
            date = str(row[4])[:10]
            days_map.setdefault(date, []).append(_timeline_row_to_tile(row))
        days = [
            {"date": date, "count": len(photos), "photos": photos}
            for date, photos in sorted(days_map.items(), reverse=True)
        ]

        unknown: list[dict[str, Any]] = []
        if include_untimed:
            has_taken = has_taken_date(None)
            unknown_rows = (
                await self._session.execute(
                    join.where(~has_taken).order_by(desc(ResourceRow.id))
                )
            ).all()
            unknown = [_timeline_row_to_tile(row) for row in unknown_rows]
        total = sum(day["count"] for day in days) + len(unknown)
        return days, unknown, total

    def _timeline_join_select(
        self,
        *,
        include_all: bool,
        type_: ResourceType,
        category_ids: list[int] | None,
        tag_ids: list[int] | None,
        exclude_category_ids: list[int] | None = None,
        map_visible: bool | None = None,
        map_only: bool = False,
        character_ids: list[int] | None = None,
        person_ids: list[int] | None = None,
        min_lat: float | None = None,
        max_lat: float | None = None,
        min_lng: float | None = None,
        max_lng: float | None = None,
    ) -> tuple[Any, Any]:
        """Shared base query for timeline reads: resources joined to primary/thumb files."""
        primary = aliased(FileRow)
        thumb = aliased(FileRow)
        base = filter_resources(
            select(ResourceRow.id),
            type_,
            ResourceStatus.ACTIVE,
            category_ids=category_ids,
            exclude_category_ids=exclude_category_ids,
            tag_ids=tag_ids,
            timeline_visible=None if include_all else True,
            map_visible=map_visible,
            map_only=map_only,
            min_lat=min_lat,
            max_lat=max_lat,
            min_lng=min_lng,
            max_lng=max_lng,
            character_ids=character_ids,
            person_ids=person_ids,
        )
        join = (
            select(
                ResourceRow.id,
                ResourceRow.title,
                ResourceRow.type,
                primary.id.label("file_id"),
                primary.exif_taken_at,
                primary.exif_lat,
                primary.exif_lng,
                primary.width,
                primary.height,
                primary.duration,
                thumb.id.label("thumb_id"),
            )
            .select_from(ResourceRow)
            .join(
                primary,
                and_(
                    primary.resource_id == ResourceRow.id,
                    primary.role == FILE_ROLE_PRIMARY,
                ),
            )
            .outerjoin(
                thumb,
                and_(
                    thumb.resource_id == ResourceRow.id,
                    thumb.role == FILE_ROLE_THUMBNAIL,
                ),
            )
            .where(ResourceRow.id.in_(base))
        )
        return join, primary

    @staticmethod
    def _apply_timeline_date_filters(
        stmt,
        primary,
        *,
        year: int | None,
        month: int | None,
        date_from: str | None,
        date_to: str | None,
    ):
        """Apply year/month/date range filters shared by timeline reads."""
        if year is not None:
            stmt = stmt.where(func.substr(primary.exif_taken_at, 1, 4) == f"{year:04d}")
        if month is not None:
            if year is not None:
                stmt = stmt.where(
                    func.substr(primary.exif_taken_at, 1, 7) == f"{year:04d}-{month:02d}"
                )
            else:
                stmt = stmt.where(func.substr(primary.exif_taken_at, 6, 2) == f"{month:02d}")
        if date_from is not None:
            stmt = stmt.where(func.substr(primary.exif_taken_at, 1, 10) >= date_from[:10])
        if date_to is not None:
            stmt = stmt.where(func.substr(primary.exif_taken_at, 1, 10) <= date_to[:10])
        return stmt

    async def timeline_photo_page(
        self,
        *,
        include_all: bool,
        type_: ResourceType,
        year: int | None,
        month: int | None,
        category_ids: list[int] | None,
        tag_ids: list[int] | None,
        limit: int,
        exclude_category_ids: list[int] | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        include_untimed: bool = False,
        map_visible: bool | None = None,
        map_only: bool = False,
        character_ids: list[int] | None = None,
        person_ids: list[int] | None = None,
        min_lat: float | None = None,
        max_lat: float | None = None,
        min_lng: float | None = None,
        max_lng: float | None = None,
        cursor_taken_at: str | None = None,
        cursor_id: int | None = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Single-type timeline window ordered by (taken_at desc, id desc), untimed last.

        Dated tiles are returned first in keyset order; untimed tiles (id desc)
        follow them. Passing ``cursor_taken_at=None`` with ``cursor_id`` set
        means the caller already consumed every dated tile, so only untimed
        tiles older than ``cursor_id`` are read.
        """
        join, primary = self._timeline_join_select(
            include_all=include_all,
            type_=type_,
            category_ids=category_ids,
            exclude_category_ids=exclude_category_ids,
            tag_ids=tag_ids,
            map_visible=map_visible,
            map_only=map_only,
            character_ids=character_ids,
            person_ids=person_ids,
            min_lat=min_lat,
            max_lat=max_lat,
            min_lng=min_lng,
            max_lng=max_lng,
        )
        untimed_phase = cursor_id is not None and cursor_taken_at is None

        dated: list[dict[str, Any]] = []
        if not untimed_phase:
            dated_stmt = join.where(primary.exif_taken_at.is_not(None))
            dated_stmt = self._apply_timeline_date_filters(
                dated_stmt,
                primary,
                year=year,
                month=month,
                date_from=date_from,
                date_to=date_to,
            )
            if cursor_taken_at is not None and cursor_id is not None:
                dated_stmt = dated_stmt.where(
                    or_(
                        primary.exif_taken_at < cursor_taken_at,
                        and_(
                            primary.exif_taken_at == cursor_taken_at,
                            ResourceRow.id < cursor_id,
                        ),
                    )
                )
            dated_rows = (
                await self._session.execute(
                    dated_stmt.order_by(
                        desc(primary.exif_taken_at), desc(ResourceRow.id)
                    ).limit(limit)
                )
            ).all()
            dated = [_timeline_row_to_tile(row) for row in dated_rows]

        unknown: list[dict[str, Any]] = []
        if include_untimed:
            unknown_stmt = join.where(~has_taken_date(None))
            if untimed_phase and cursor_id is not None:
                unknown_stmt = unknown_stmt.where(ResourceRow.id < cursor_id)
            unknown_rows = (
                await self._session.execute(
                    unknown_stmt.order_by(desc(ResourceRow.id)).limit(limit)
                )
            ).all()
            unknown = [_timeline_row_to_tile(row) for row in unknown_rows]
        return dated, unknown

    async def timeline_photo_total(
        self,
        *,
        include_all: bool,
        type_: ResourceType,
        year: int | None,
        month: int | None,
        category_ids: list[int] | None,
        tag_ids: list[int] | None,
        exclude_category_ids: list[int] | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        include_untimed: bool = False,
        map_visible: bool | None = None,
        map_only: bool = False,
        character_ids: list[int] | None = None,
        person_ids: list[int] | None = None,
        min_lat: float | None = None,
        max_lat: float | None = None,
        min_lng: float | None = None,
        max_lng: float | None = None,
    ) -> int:
        """Total tile count matching a timeline query (all pages)."""
        join, primary = self._timeline_join_select(
            include_all=include_all,
            type_=type_,
            category_ids=category_ids,
            exclude_category_ids=exclude_category_ids,
            tag_ids=tag_ids,
            map_visible=map_visible,
            map_only=map_only,
            character_ids=character_ids,
            person_ids=person_ids,
            min_lat=min_lat,
            max_lat=max_lat,
            min_lng=min_lng,
            max_lng=max_lng,
        )
        dated_stmt = join.where(primary.exif_taken_at.is_not(None))
        dated_stmt = self._apply_timeline_date_filters(
            dated_stmt,
            primary,
            year=year,
            month=month,
            date_from=date_from,
            date_to=date_to,
        )
        total = int(
            await self._session.scalar(
                select(func.count()).select_from(dated_stmt.subquery())
            )
            or 0
        )
        if include_untimed:
            total += int(
                await self._session.scalar(
                    select(func.count()).select_from(
                        join.where(~has_taken_date(None)).subquery()
                    )
                )
                or 0
            )
        return total
