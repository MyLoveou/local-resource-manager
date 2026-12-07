"""Category tree service: read, filter, and manage categories."""

from __future__ import annotations

from fastapi import HTTPException

from app.library.application.schemas import CategoryNode
from app.library.domain.models import Category, ResourceType
from app.library.infrastructure.repositories_categories import CategoryRepository
from app.library.infrastructure.repositories_views import SavedViewRepository


class CategoryService:
    """每类型分类树：树查询、管理、资源分类校验。"""

    def __init__(self, categories: CategoryRepository, saved_views: SavedViewRepository):
        self._categories = categories
        self._saved_views = saved_views

    async def tree(
        self, type_: ResourceType, *, include_private: bool = True
    ) -> list[CategoryNode]:
        rows = await self._categories.list_rows(type_)
        counts = await self._categories.counts(type_, include_private=include_private)
        nodes: dict[int, CategoryNode] = {}
        for row in rows:
            nodes[row.id] = CategoryNode(
                id=row.id,
                type=type_,
                parent_id=row.parent_id,
                name=row.name,
                sort=row.sort,
                is_system=bool(row.is_system),
                private=bool(row.private),
                count=counts.get(row.id, 0),
            )
        roots: list[CategoryNode] = []
        for node in nodes.values():
            parent = nodes.get(node.parent_id) if node.parent_id is not None else None
            if parent is None:
                roots.append(node)
            else:
                parent.children.append(node)

        def strip_hidden(items: list[CategoryNode]) -> list[CategoryNode]:
            if include_private:
                return items
            kept: list[CategoryNode] = []
            for item in items:
                if item.private:
                    continue
                item.children = strip_hidden(item.children)
                kept.append(item)
            return kept

        visible = [
            node
            for node in strip_hidden(roots)
            if not (node.is_system and not node.children and node.count == 0)
        ]
        return sorted(visible, key=lambda item: (item.sort, item.name.lower()))

    async def create(
        self,
        type_: ResourceType,
        parent_id: int | None,
        name: str,
        sort: int,
        private: bool = False,
    ) -> Category:
        cleaned = (name or "").strip()
        if not cleaned:
            raise HTTPException(status_code=422, detail="name required")
        parent = await self._categories.get(parent_id) if parent_id is not None else None
        if parent_id is not None and parent is None:
            raise HTTPException(status_code=422, detail="parent not found")
        if parent is not None and parent.type != type_:
            raise HTTPException(status_code=422, detail="parent type mismatch")
        if await self._categories.depth(parent_id) + 1 > 4:
            raise HTTPException(status_code=422, detail="category depth exceeded")
        if await self._categories.name_exists(type_, parent_id, cleaned):
            raise HTTPException(status_code=409, detail="category name exists")
        return await self._categories.create(type_, parent_id, cleaned, sort, private)

    async def patch(
        self,
        category_id: int,
        *,
        name: str | None,
        parent_id: int | None,
        update_parent: bool,
        sort: int | None,
        private: bool | None = None,
    ) -> Category:
        existing = await self._categories.get(category_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="category not found")
        if existing.is_system and (
            update_parent or (name is not None and name.strip() != existing.name)
        ):
            raise HTTPException(status_code=409, detail="system category")
        next_name = existing.name if name is None else name.strip()
        if not next_name:
            raise HTTPException(status_code=422, detail="name required")
        next_parent = parent_id if update_parent else existing.parent_id
        if next_parent is not None:
            parent = await self._categories.get(next_parent)
            if parent is None or parent.type != existing.type:
                raise HTTPException(status_code=422, detail="parent type mismatch")
            descendants = await self._categories.descendant_ids([category_id])
            if next_parent in descendants:
                raise HTTPException(status_code=409, detail="category cycle")
            height = await self._categories.subtree_height(category_id)
            if await self._categories.depth(next_parent) + height > 4:
                raise HTTPException(status_code=422, detail="category depth exceeded")
        if await self._categories.name_exists(
            existing.type, next_parent, next_name, exclude_id=category_id
        ):
            raise HTTPException(status_code=409, detail="category name exists")
        updated = await self._categories.update(
            category_id,
            name=next_name,
            parent_id=next_parent,
            sort=sort,
            private=private,
            update_parent=update_parent,
        )
        assert updated is not None
        return updated

    async def delete(self, category_id: int) -> None:
        existing = await self._categories.get(category_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="category not found")
        if existing.is_system:
            raise HTTPException(status_code=409, detail="system category")
        if await self._categories.has_children(category_id):
            raise HTTPException(status_code=409, detail="category has children")
        if await self._categories.has_resources(category_id):
            raise HTTPException(status_code=409, detail="category has resources")
        await self._categories.delete(category_id)
        await self._saved_views.remove_category(category_id)

    async def validate_ids(self, type_: ResourceType, ids: list[int]) -> list[int]:
        unique = list(dict.fromkeys(ids))
        categories = [await self._categories.get(category_id) for category_id in unique]
        if any(category is None for category in categories):
            raise HTTPException(status_code=422, detail="category not found")
        if any(category.type != type_ for category in categories if category is not None):
            raise HTTPException(status_code=422, detail="category type mismatch")
        return unique

    async def expand_ids(self, ids: list[int]) -> list[int]:
        return await self._categories.descendant_ids(ids)
