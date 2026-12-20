"""资源库查询用例：LibraryQueryService（概览、列表、部分更新、软删、换封面）。

写操作（字幕/待办/回收站/批量）在 library_maintenance.LibraryMaintenanceMixin。
"""
from pathlib import Path

from app.library.application.covers import CoverNotAllowedError, attach_cover_image
from app.library.application.library_maintenance import LibraryMaintenanceMixin
from app.library.application.list_query import (
    allowed_sorts,
    format_mixed_cursor,
    normalize_q,
    parse_mixed_cursor,
)
from app.library.application.media_probe import normalize_taken_at
from app.library.application.packages.layouts import layout_for
from app.library.application.packages.resource_package import ResourcePackage, default_library_store
from app.library.application.schemas import (
    CoverReplace,
    HomeSummary,
    Overview,
    ResourcePage,
    ResourcePatch,
    ResourceSortField,
    ResourceStats,
    TaskSummary,
)
from app.library.application.workbench import active_work, recent_consumption
from app.library.domain.media_filters import MediaFilters
from app.library.domain.media_types import COVER_EXTENSIONS, FILE_ROLE_PRIMARY
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.domain.type_profile import allows_user_cover
from app.library.infrastructure.repositories import (
    CategoryRepository,
    CollectionRepository,
    ResourceRepository,
    SavedViewRepository,
    TaskSummaryRepository,
)
from app.shared.config import settings
from app.shared.errors import AppError
from app.shared.fs.file_ops import FileOps


class LibraryQueryService(LibraryMaintenanceMixin):
    """资源库用例：概览、列表、部分更新、软删、换封面。"""

    def __init__(
        self,
        resources: ResourceRepository,
        tasks: TaskSummaryRepository,
        *,
        file_ops: FileOps | None = None,
        store_root: Path | None = None,
        categories: CategoryRepository | None = None,
        collections: CollectionRepository | None = None,
        saved_views: SavedViewRepository | None = None,
    ):
        self._resources = resources
        self._tasks = tasks
        self._ops = file_ops or FileOps()
        self._store = store_root or default_library_store(settings.db_path)
        self._categories = categories or CategoryRepository(resources.session)
        self._collections = collections or CollectionRepository(resources.session)
        self._saved_views = saved_views or SavedViewRepository(resources.session)

    async def overview(self) -> Overview:
        """首页概览：统计 + 预览图 + 最近添加 + 合集 + 已保存时间线。"""
        stats = await self._resources.stats()
        stats["previews_by_type"] = await self._resources.previews_by_type()
        return Overview(
            stats=ResourceStats(**stats),
            recent=await self._resources.recent(limit=12),
            tasks=TaskSummary(**await self._tasks.summary()),
            active_work=await active_work(self._resources.session),
            recent_consumption=await recent_consumption(self._resources.session),
        )

    async def home(self) -> HomeSummary:
        """资源工作台聚合：在 overview 上补合集与保存时间线。"""
        overview = await self.overview()
        collections = await self._collections.list()
        saved_views = await self._saved_views.list("timeline")
        collection_cards = [
            {
                "cardType": "collection",
                "id": item.id,
                "title": item.title,
                "memberCount": item.member_count,
                "updatedAt": item.updated_at,
                "previewThumbnails": item.preview_thumbnails,
            }
            for item in collections
            if item.id is not None
        ]
        return HomeSummary(
            stats=overview.stats,
            recent=overview.recent,
            tasks=overview.tasks,
            active_work=overview.active_work,
            recent_consumption=overview.recent_consumption,
            collections=collection_cards,
            saved_timelines=saved_views,
        )

    async def list_page(
        self,
        type_: ResourceType | None,
        status: ResourceStatus | None,
        limit: int,
        offset: int,
        sort: ResourceSortField,
        order: str,
        *,
        after_created_at: str | None = None,
        after_id: int | None = None,
        q: str | None = None,
        tag_ids: list[int] | None = None,
        category_id: int | None = None,
        category_ids: list[int] | None = None,
        uncategorized: bool = False,
        after_key: str | None = None,
        include_collected: bool = False,
        taken_date: str | None = None,
        untimed: bool = False,
        timeline_visible: bool | None = None,
        timeline_media: bool = False,
        map_visible: bool | None = None,
        map_only: bool = False,
        character_ids: list[int] | None = None,
        person_ids: list[int] | None = None,
        private: bool = False,
        media: MediaFilters | None = None,
        include_total: bool = True,
    ) -> ResourcePage:
        """分页列表。q/tagIds/categoryId/sort 服务端过滤；非法 sort 422。

        默认不显示已归集到合集的资源（include_collected=True 或有关键词时显示）。
        private=True 时只返回隐私库内的资源（+ 专属入口使用）。
        """
        query = normalize_q(q)
        tags = tag_ids or []
        category_filter = list(dict.fromkeys(category_ids or ([] if category_id is None else [category_id])))
        expanded_category_ids = await self._categories.descendant_ids(category_filter)
        if sort.value not in allowed_sorts(type_):
            raise AppError(status_code=422, detail="sort not allowed")
        exclude_collected = (
            not include_collected
            and not query
            and (status is None or status == ResourceStatus.ACTIVE)
        )
        # 全库混排：type 为空、无任何过滤、默认排序时，资源与合集按时间混排。
        # 翻页用 keyset 游标（next_key="<ts>|<kind>" + next_id=rid），不能退 offset：
        # 前端 loadMore 不传 offset，退回就等于反复取首页。
        mixed_cursor = parse_mixed_cursor(after_key)
        mixed_ok = (
            type_ is None
            and (status is None or status == ResourceStatus.ACTIVE)
            and not query and not tags and category_id is None and not category_ids
            and not uncategorized and sort.value == "createdAt" and order == "desc"
            and taken_date is None and not untimed
            and timeline_visible is None and not timeline_media and map_visible is None
            and not map_only and not character_ids and not person_ids and not private
            and (media is None or not media.active)
            and (after_key is None or (mixed_cursor is not None and after_id is not None))
        )
        if mixed_ok:
            keyset = mixed_cursor is not None and after_id is not None
            items, total, has_more, cursor = await self._resources.list_mixed(
                limit,
                0 if keyset else offset,
                exclude_collected=exclude_collected,
                include_total=include_total,
                after_ts=mixed_cursor[0] if keyset else None,
                after_kind=mixed_cursor[1] if keyset else None,
                after_id=after_id if keyset else None,
            )
            next_cursor = bool(has_more and cursor is not None)
            return ResourcePage(
                items=items,
                total=total,
                limit=limit,
                offset=0 if keyset else offset,
                has_more=has_more,
                next_key=format_mixed_cursor(cursor) if next_cursor else None,
                next_id=cursor[2] if next_cursor else None,
            )
        fetch = limit + 1
        cursor_key = after_key
        if cursor_key is None and after_created_at is not None and sort.value == "createdAt":
            cursor_key = after_created_at
        use_keyset = cursor_key is not None and after_id is not None
        items, keys = await self._resources.list_with_sort_keys(
            type_,
            status,
            fetch,
            0 if use_keyset else offset,
            order,
            sort=sort.value,
            q=query,
            tag_ids=tags,
            category_id=None,
            category_ids=expanded_category_ids,
            uncategorized=uncategorized,
            after_key=cursor_key if use_keyset else None,
            after_id=after_id if use_keyset else None,
            exclude_collected=exclude_collected,
            taken_date=taken_date,
            untimed=untimed,
            timeline_visible=timeline_visible,
            timeline_media=timeline_media,
            map_visible=map_visible,
            map_only=map_only,
            character_ids=character_ids,
            person_ids=person_ids,
            private=private,
            media=media,
        )
        has_more = len(items) > limit
        items = items[:limit]
        keys = keys[:limit]
        total = None
        if include_total:
            total = await self._resources.count(
                type_,
                status,
                q=query,
                tag_ids=tags,
                category_id=None,
                category_ids=expanded_category_ids,
                uncategorized=uncategorized,
                exclude_collected=exclude_collected,
                taken_date=taken_date,
                untimed=untimed,
                timeline_visible=timeline_visible,
                timeline_media=timeline_media,
                map_visible=map_visible,
                map_only=map_only,
                character_ids=character_ids,
                person_ids=person_ids,
                private=private,
                media=media,
            )
        last = items[-1] if items else None
        next_key = keys[-1] if has_more and keys else None
        next_created = next_key if has_more and sort.value == "createdAt" else None
        return ResourcePage(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
            has_more=has_more,
            next_created_at=next_created,
            next_id=last.id if has_more and last is not None else None,
            next_key=next_key,
        )

    async def patch(self, resource_id: int, body: ResourcePatch) -> Resource | None:
        """部分更新标题/描述/评分；可选按名绑定分类、整表替换标签。"""
        existing = await self._resources.get(resource_id)
        if existing is None:
            return None
        data = body.model_dump(exclude_unset=True)
        data.pop("tag_names", None)
        data.pop("category_ids", None)
        data.pop("exif_taken_at", None)
        data.pop("character_ids", None)
        data.pop("person_ids", None)
        data.pop("magnets", None)
        if "author" in data:
            raw_author = data["author"]
            data["author"] = raw_author.strip() if isinstance(raw_author, str) and raw_author.strip() else None
        for key, value in data.items():
            setattr(existing, key, value)
        existing._touch()
        updated = await self._resources.update(resource_id, existing, commit=False)
        if updated is None:
            return None
        if "category_ids" in body.model_fields_set:
            ids = list(dict.fromkeys(body.category_ids or []))
            categories = [await self._categories.get(category_id) for category_id in ids]
            if any(category is None for category in categories):
                raise AppError(status_code=422, detail="category not found")
            if any(category.type != existing.type for category in categories if category is not None):
                raise AppError(status_code=422, detail="category type mismatch")
            await self._resources.set_categories(resource_id, ids, commit=False)
        if "tag_names" in body.model_fields_set:
            await self._resources.replace_tags(resource_id, body.tag_names or [], commit=False)
        if "exif_taken_at" in body.model_fields_set:
            if existing.type != ResourceType.IMAGE:
                raise ValueError("exif taken at only for image")
            raw_taken = body.exif_taken_at
            if raw_taken is None or (isinstance(raw_taken, str) and not raw_taken.strip()):
                normalized = None
            else:
                normalized = normalize_taken_at(raw_taken)
                if normalized is None:
                    raise ValueError("invalid taken at")
            primary = await self._resources.get_file_by_role(resource_id, FILE_ROLE_PRIMARY)
            if primary is None:
                raise ValueError("primary file missing")
            await self._resources.update_file_exif_taken_at(primary.id, normalized, commit=False)
        if "character_ids" in body.model_fields_set:
            ids = list(dict.fromkeys(body.character_ids or []))
            from app.library.infrastructure.repositories import CharacterRepository
            character_repo = CharacterRepository(self._resources.session)
            selected = [await character_repo.get(character_id) for character_id in ids]
            if any(character is None for character in selected):
                raise AppError(status_code=422, detail="character not found")
            await character_repo.set_resources(resource_id, ids, commit=False)
        if "person_ids" in body.model_fields_set:
            ids = list(dict.fromkeys(body.person_ids or []))
            from app.library.infrastructure.repositories import PersonRepository
            person_repo = PersonRepository(self._resources.session)
            selected = [await person_repo.get(person_id) for person_id in ids]
            if any(person is None for person in selected):
                raise AppError(status_code=422, detail="person not found")
            await person_repo.set_resources(resource_id, ids, commit=False)
        if "magnets" in body.model_fields_set:
            if existing.type != ResourceType.AV:
                raise AppError(status_code=422, detail="magnets are only supported for av resources")
            # 多条磁力存进已有的 extra JSON（无需迁移）；保留 extra 里其它站点字段。
            existing.extra = {**(existing.extra or {}), "magnets": list(body.magnets or [])}
            existing._touch()
            await self._resources.update(resource_id, existing, commit=False)
        await self._resources.commit()
        return await self._resources.get(resource_id)

    async def replace_cover(self, resource_id: int, body: CoverReplace) -> Resource | None:
        """复制本机图片为 cover 角色，不改 primary。图片禁止。"""
        src = Path(body.path)
        if not src.is_file() or src.suffix.lower() not in COVER_EXTENSIONS:
            raise ValueError("invalid cover path")
        existing = await self._resources.get(resource_id)
        if existing is None or existing.id is None:
            return None
        if not allows_user_cover(existing.type):
            raise CoverNotAllowedError()
        layout = layout_for(existing.type)
        if layout is None:
            raise ValueError("unsupported type")
        package = ResourcePackage(
            self._store,
            existing.type,
            existing.id,
            self._ops,
            cover_falls_back_to_primary=layout.cover_falls_back_to_primary,
        )
        from app.library.application.covers.origin import COVER_ORIGIN_USER

        ok = await attach_cover_image(
            self._resources,
            existing,
            package,
            src,
            COVER_ORIGIN_USER,
            honor_user_lock=False,
        )
        if not ok:
            raise ValueError("cover write failed")
        return await self._resources.get(resource_id)
