"""Resource listing with sort keys and cursor normalization (extracted from ResourceRepository)."""

from __future__ import annotations

from sqlalchemy import asc, desc, select

from app.library.domain.media_filters import MediaFilters
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.orm import ResourceRow
from app.library.infrastructure.repositories_common import _orm_to_resource
from app.library.infrastructure.resource_query import (
    filter_resources,
    resource_keyset_clause,
)
from app.library.infrastructure.resource_sort import preaggregated_sort, resource_sort_expr

# 游标键在 URL/JSON 里是字符串；这些排序值是数字，直接拿字符串和数值列比较
# 会按 SQLite 存储类先后（数字恒小于文本）得到错误的分页。比较前转回数字。
_NUMERIC_SORT_KEYS = frozenset({
    "rating", "size", "width", "height", "duration", "bitrate",
    "pixelArea", "resolution", "pageCount", "episodeCount",
})


class ResourceListingMixin:
    async def list_with_sort_keys(
        self,
        type_: ResourceType | None = None,
        status: ResourceStatus | None = None,
        limit: int = 50,
        offset: int = 0,
        order: str = "desc",
        *,
        sort: str = "createdAt",
        q: str | None = None,
        tag_ids: list[int] | None = None,
        category_id: int | None = None,
        after_key: str | None = None,
        after_created_at: str | None = None,
        after_id: int | None = None,
        exclude_collected: bool = False,
        taken_date: str | None = None,
        untimed: bool = False,
        timeline_visible: bool | None = None,
        timeline_media: bool = False,
        category_ids: list[int] | None = None,
        uncategorized: bool = False,
        map_visible: bool | None = None,
        map_only: bool = False,
        character_ids: list[int] | None = None,
        person_ids: list[int] | None = None,
        private: bool = False,
        media: MediaFilters | None = None,
    ) -> tuple[list[Resource], list[str]]:
        from app.library.application.list_query import NULL_CURSOR, serialize_sort_value

        cursor_key = after_key
        if cursor_key is None and after_created_at is not None and sort == "createdAt":
            cursor_key = after_created_at
        use_keyset = cursor_key is not None and after_id is not None
        if use_keyset and cursor_key != NULL_CURSOR and sort in _NUMERIC_SORT_KEYS:
            try:
                cursor_key = float(cursor_key) if "." in cursor_key else int(cursor_key)
            except ValueError:
                pass
        preaggregated = preaggregated_sort(
            sort,
            type_value=type_.value if type_ is not None else None,
            status_value=status.value if status is not None else None,
            private_only=private,
        )
        if preaggregated is not None:
            # 文件/集数派生排序：按 resource_id 一次 GROUP BY 预聚合再 LEFT JOIN。
            # 原先每行在 SELECT 与 ORDER BY 里重复跑相关聚合子查询；无文件时
            # MAX/SUM 仍为 NULL，pageCount/episodeCount 与标量 count(*) 一样补 0。
            totals, sort_expr = preaggregated
            stmt = select(ResourceRow, sort_expr.label("sort_value")).outerjoin(
                totals, totals.c.resource_id == ResourceRow.id
            )
        else:
            sort_expr = resource_sort_expr(sort)
            stmt = select(ResourceRow, sort_expr.label("sort_value"))
        stmt = filter_resources(
            stmt,
            type_, status, q, tag_ids, category_id, exclude_collected,
            taken_date, untimed, timeline_visible, timeline_media,
            category_ids, uncategorized, None, map_visible, map_only, character_ids, person_ids,
            private=private,
            media=media,
        )
        stmt = stmt.order_by(sort_expr.is_(None), desc(sort_expr) if order == "desc" else asc(sort_expr), desc(ResourceRow.id) if order == "desc" else asc(ResourceRow.id))
        if use_keyset:
            stmt = stmt.where(resource_keyset_clause(sort_expr, order, cursor_key, after_id)).limit(limit)
        else:
            stmt = stmt.limit(limit).offset(offset)
        rows = (await self._session.execute(stmt)).all()
        resources = await self._attach_thumbnail_paths([_orm_to_resource(row[0]) for row in rows])
        await self.attach_categories(resources)
        await self.attach_scrape_pending(resources)
        await self.attach_primary_files(resources)
        keys = [serialize_sort_value(row[1]) for row in rows]
        return resources, keys
