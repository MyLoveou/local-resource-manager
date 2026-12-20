"""Photo timeline query/pagination (keyset cursor) for the photos service."""

from __future__ import annotations

import base64
import json
from typing import Any

from app.library.application.schemas import (
    PhotoTile,
    PhotoTimeline,
    PhotoTimelineDay,
)
from app.library.domain.models import CategoryRule, ResourceType
from app.library.domain.type_profile import PHOTO_VIEW_TYPES
from app.library.infrastructure.repositories import ResourceRepository, CategoryRepository

PAGE_LIMIT_MAX = 1000


class InvalidTimelineCursor(ValueError):
    """时间线分页游标无法解析。"""


def _encode_cursor(*, taken_at: str | None, resource_id: int) -> str:
    payload = json.dumps(
        {"t": taken_at, "i": int(resource_id)},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return base64.urlsafe_b64encode(payload.encode("utf-8")).decode("ascii").rstrip("=")


def _decode_cursor(cursor: str) -> tuple[str | None, int]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        payload = json.loads(
            base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        )
    except (ValueError, UnicodeDecodeError) as exc:
        raise InvalidTimelineCursor("invalid cursor") from exc
    if not isinstance(payload, dict):
        raise InvalidTimelineCursor("invalid cursor")
    taken_at = payload.get("t")
    resource_id = payload.get("i")
    if taken_at is not None and not isinstance(taken_at, str):
        raise InvalidTimelineCursor("invalid cursor")
    if not isinstance(resource_id, int) or isinstance(resource_id, bool):
        raise InvalidTimelineCursor("invalid cursor")
    return taken_at, resource_id


class TimelineMixin:
    """Timeline queries; expects ``_resources`` and ``_categories`` on the host."""

    _resources: ResourceRepository
    _categories: CategoryRepository

    async def timeline(
        self,
        *,
        include_all: bool,
        scope: str | None = None,
        year: int | None,
        month: int | None,
        image_rule: CategoryRule | None = None,
        video_rule: CategoryRule | None = None,
        tag_ids: list[int] | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        include_untimed: bool = False,
        type_: ResourceType | None = None,
        category_ids: list[int] | None = None,
        map_visible: bool | None = None,
        map_only: bool = False,
        min_lat: float | None = None,
        max_lat: float | None = None,
        min_lng: float | None = None,
        max_lng: float | None = None,
        character_ids: list[int] | None = None,
        person_ids: list[int] | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> PhotoTimeline:
        """时间线；``limit`` 为 None 时返回全量（旧契约），否则返回 keyset 分页窗口。

        视口参数 ``min_lat/max_lat/min_lng/max_lng`` 四者齐全时只保留
        primary 文件坐标落在视口内（含边界）的资源。
        """
        if scope is None:
            scope = (type_ or ResourceType.IMAGE).value
        rules = {ResourceType.IMAGE: image_rule, ResourceType.VIDEO: video_rule}
        resolved: list[tuple[ResourceType, list[int], list[int]]] = []
        for view_type in PHOTO_VIEW_TYPES:
            if scope != "media" and scope != view_type.value:
                continue
            rule = rules.get(view_type)
            if rule is None:
                legacy_include = category_ids if scope == view_type.value else None
                rule = CategoryRule(include=legacy_include or [])
            resolved.append(
                (
                    view_type,
                    await self._categories.descendant_ids(rule.include),
                    await self._categories.descendant_ids(rule.exclude),
                )
            )
        filters: dict[str, Any] = {
            "include_all": include_all,
            "year": year,
            "month": month,
            "tag_ids": tag_ids,
            "date_from": date_from,
            "date_to": date_to,
            "include_untimed": include_untimed,
            "map_visible": map_visible,
            "map_only": map_only,
            "min_lat": min_lat,
            "max_lat": max_lat,
            "min_lng": min_lng,
            "max_lng": max_lng,
            "character_ids": character_ids,
            "person_ids": person_ids,
        }
        if limit is None:
            return await self._timeline_all(resolved, **filters)
        if limit < 1 or limit > PAGE_LIMIT_MAX:
            raise ValueError("limit out of range")
        return await self._timeline_page(resolved, limit=limit, cursor=cursor, **filters)

    async def _timeline_all(
        self,
        resolved: list[tuple[ResourceType, list[int], list[int]]],
        *,
        include_all: bool,
        year: int | None,
        month: int | None,
        tag_ids: list[int] | None,
        date_from: str | None,
        date_to: str | None,
        include_untimed: bool,
        map_visible: bool | None,
        map_only: bool,
        character_ids: list[int] | None,
        person_ids: list[int] | None,
        min_lat: float | None = None,
        max_lat: float | None = None,
        min_lng: float | None = None,
        max_lng: float | None = None,
    ) -> PhotoTimeline:
        result: list[tuple[list[dict], list[dict], int]] = []
        for view_type, include_ids, exclude_ids in resolved:
            result.append(
                await self._resources.timeline_photos(
                    include_all=include_all,
                    type_=view_type,
                    year=year,
                    month=month,
                    category_ids=include_ids,
                    exclude_category_ids=exclude_ids,
                    tag_ids=tag_ids,
                    date_from=date_from,
                    date_to=date_to,
                    include_untimed=include_untimed,
                    map_visible=map_visible,
                    map_only=map_only,
                    character_ids=character_ids,
                    person_ids=person_ids,
                    min_lat=min_lat,
                    max_lat=max_lat,
                    min_lng=min_lng,
                    max_lng=max_lng,
                )
            )

        days_by_date: dict[str, list[dict]] = {}
        unknown: list[dict] = []
        total = 0
        for days, unknown_rows, part_total in result:
            total += part_total
            for day in days:
                days_by_date.setdefault(day["date"], []).extend(day["photos"])
            unknown.extend(unknown_rows)
        days = [
            {
                "date": date,
                "count": len(photos),
                "photos": sorted(
                    photos,
                    key=lambda photo: (photo.get("taken_at") or "", photo["id"]),
                    reverse=True,
                ),
            }
            for date, photos in sorted(days_by_date.items(), reverse=True)
        ]
        unknown = sorted(
            unknown,
            key=lambda photo: (photo.get("taken_at") or "", photo["id"]),
            reverse=True,
        )
        return PhotoTimeline(
            days=[
                PhotoTimelineDay(
                    date=day["date"],
                    count=day["count"],
                    photos=[PhotoTile(**photo) for photo in day["photos"]],
                )
                for day in days
            ],
            unknown_count=len(unknown),
            unknown_photos=[PhotoTile(**photo) for photo in unknown],
            total=total,
        )

    async def _timeline_page(
        self,
        resolved: list[tuple[ResourceType, list[int], list[int]]],
        *,
        limit: int,
        cursor: str | None,
        include_all: bool,
        year: int | None,
        month: int | None,
        tag_ids: list[int] | None,
        date_from: str | None,
        date_to: str | None,
        include_untimed: bool,
        map_visible: bool | None,
        map_only: bool,
        character_ids: list[int] | None,
        person_ids: list[int] | None,
        min_lat: float | None = None,
        max_lat: float | None = None,
        min_lng: float | None = None,
        max_lng: float | None = None,
    ) -> PhotoTimeline:
        cursor_taken_at: str | None = None
        cursor_id: int | None = None
        if cursor is not None:
            cursor_taken_at, cursor_id = _decode_cursor(cursor)
        fetch = limit + 1
        dated: list[dict] = []
        unknown: list[dict] = []
        total = 0
        for view_type, include_ids, exclude_ids in resolved:
            dated_rows, unknown_rows = await self._resources.timeline_photo_page(
                include_all=include_all,
                type_=view_type,
                year=year,
                month=month,
                category_ids=include_ids,
                exclude_category_ids=exclude_ids,
                tag_ids=tag_ids,
                date_from=date_from,
                date_to=date_to,
                include_untimed=include_untimed,
                map_visible=map_visible,
                map_only=map_only,
                character_ids=character_ids,
                person_ids=person_ids,
                min_lat=min_lat,
                max_lat=max_lat,
                min_lng=min_lng,
                max_lng=max_lng,
                limit=fetch,
                cursor_taken_at=cursor_taken_at,
                cursor_id=cursor_id,
            )
            dated.extend(dated_rows)
            unknown.extend(unknown_rows)
            total += await self._resources.timeline_photo_total(
                include_all=include_all,
                type_=view_type,
                year=year,
                month=month,
                category_ids=include_ids,
                exclude_category_ids=exclude_ids,
                tag_ids=tag_ids,
                date_from=date_from,
                date_to=date_to,
                include_untimed=include_untimed,
                map_visible=map_visible,
                map_only=map_only,
                character_ids=character_ids,
                person_ids=person_ids,
                min_lat=min_lat,
                max_lat=max_lat,
                min_lng=min_lng,
                max_lng=max_lng,
            )
        dated.sort(key=lambda photo: (photo.get("taken_at") or "", photo["id"]), reverse=True)
        unknown.sort(key=lambda photo: photo["id"], reverse=True)
        ordered = dated + unknown
        page_photos = ordered[:limit]
        has_more = len(ordered) > limit

        days_by_date: dict[str, list[dict]] = {}
        unknown_photos: list[dict] = []
        for photo in page_photos:
            taken_at = photo.get("taken_at")
            if taken_at:
                days_by_date.setdefault(str(taken_at)[:10], []).append(photo)
            else:
                unknown_photos.append(photo)
        next_cursor = None
        if has_more and page_photos:
            last = page_photos[-1]
            next_cursor = _encode_cursor(
                taken_at=last.get("taken_at"), resource_id=last["id"]
            )
        return PhotoTimeline(
            days=[
                PhotoTimelineDay(
                    date=date,
                    count=len(photos),
                    photos=[PhotoTile(**photo) for photo in photos],
                )
                for date, photos in sorted(days_by_date.items(), reverse=True)
            ],
            unknown_count=len(unknown_photos),
            unknown_photos=[PhotoTile(**photo) for photo in unknown_photos],
            total=total,
            has_more=has_more,
            next_cursor=next_cursor,
        )
