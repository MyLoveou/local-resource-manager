"""Resource listing with sort keys and cursor normalization (extracted from ResourceRepository)."""

from __future__ import annotations

from sqlalchemy import asc, desc, func, select

from app.library.domain.media_filters import MediaFilters
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.orm import FileRow, ResourceRow
from app.library.infrastructure.repositories_common import _orm_to_resource
from app.library.infrastructure.resource_query import (
    filter_resources,
    resource_keyset_clause,
    resource_sort_expr,
)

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

        sort_expr = resource_sort_expr(sort)
        cursor_key = after_key
        if cursor_key is None and after_created_at is not None and sort == "createdAt":
            cursor_key = after_created_at
        use_keyset = cursor_key is not None and after_id is not None
        if use_keyset and cursor_key != NULL_CURSOR and sort in _NUMERIC_SORT_KEYS:
            try:
                cursor_key = float(cursor_key) if "." in cursor_key else int(cursor_key)
            except ValueError:
                pass
        if sort == "size":
            # 体积排序：先按 resource_id 一次 GROUP BY 预聚合，再 LEFT JOIN。
            # 原先每行跑 3 次相关 SUM 子查询（SELECT 一次、ORDER BY 两次）；
            # 无文件时 LEFT JOIN 的 NULL 与标量子查询的 SUM 结果一致。
            size_totals = (
                select(
                    FileRow.resource_id.label("resource_id"),
                    func.sum(FileRow.size).label("total_size"),
                )
                .group_by(FileRow.resource_id)
                .subquery("file_size_totals")
            )
            sort_expr = size_totals.c.total_size
            stmt = select(ResourceRow, sort_expr.label("sort_value")).outerjoin(
                size_totals, size_totals.c.resource_id == ResourceRow.id
            )
        else:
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
