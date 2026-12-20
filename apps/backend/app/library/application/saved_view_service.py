"""保存的时间线筛选器用例（SavedViewService）。"""
from app.library.application.schemas import SavedViewCreate, SavedViewFilters, SavedViewPatch
from app.library.domain.models import ResourceType, SavedView
from app.library.infrastructure.repositories import CategoryRepository, SavedViewRepository
from app.shared.errors import AppError


class SavedViewService:
    """保存的时间线筛选器。"""

    def __init__(self, saved_views: SavedViewRepository, categories: CategoryRepository):
        self._saved_views = saved_views
        self._categories = categories

    async def list(self, scope: str | None = None, kind: str = "timeline") -> list[SavedView]:
        return await self._saved_views.list(kind, scope)

    async def get(self, view_id: int) -> SavedView:
        view = await self._saved_views.get(view_id)
        if view is None:
            raise AppError(status_code=404, detail="saved view not found")
        return view

    async def _validate_filters(self, filters: SavedViewFilters) -> None:
        for type_, rule in (
            (ResourceType.IMAGE, filters.image),
            (ResourceType.VIDEO, filters.video),
        ):
            ids = list(dict.fromkeys([*rule.include, *rule.exclude]))
            categories = [await self._categories.get(category_id) for category_id in ids]
            if any(category is None for category in categories):
                raise AppError(status_code=422, detail="category not found")
            if any(category.type != type_ for category in categories if category is not None):
                raise AppError(status_code=422, detail="category type mismatch")

    async def create(self, body: SavedViewCreate) -> SavedView:
        cleaned = body.name.strip()
        if not cleaned:
            raise AppError(status_code=422, detail="name required")
        scope = body.scope
        if "scope" not in body.model_fields_set and body.type is not None:
            scope = body.type.value
        await self._validate_filters(body.filters)
        if await self._saved_views.name_exists(body.kind, scope, cleaned):
            raise AppError(status_code=409, detail="saved view name exists")
        return await self._saved_views.create(
            kind=body.kind,
            scope=scope,
            name=cleaned,
            filters=body.filters,
            sort=body.sort,
        )

    async def patch(self, view_id: int, body: SavedViewPatch) -> SavedView:
        existing = await self.get(view_id)
        next_name = existing.name if body.name is None else body.name.strip()
        next_scope = body.scope or existing.scope
        if not next_name:
            raise AppError(status_code=422, detail="name required")
        next_filters = body.filters if body.filters is not None else existing.filters
        await self._validate_filters(next_filters)
        if await self._saved_views.name_exists(
            existing.kind, next_scope, next_name, exclude_id=view_id
        ):
            raise AppError(status_code=409, detail="saved view name exists")
        updated = await self._saved_views.update(
            view_id,
            scope=next_scope,
            name=next_name,
            filters=body.filters,
            sort=body.sort,
        )
        assert updated is not None
        return updated

    async def delete(self, view_id: int) -> None:
        await self.get(view_id)
        await self._saved_views.delete(view_id)

