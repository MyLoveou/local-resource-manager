"""Category tree repository: read, expand, count and manage."""

from __future__ import annotations

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.domain.models import Category, ResourceType
from app.library.infrastructure.orm import CategoryRow, ResourceCategoryRow
from app.library.infrastructure.repositories_common import _category_to_domain


class CategoryRepository:
    """每类型分类树：读取、后代展开、计数与管理。"""

    def __init__(self, session: AsyncSession):
        self._session = session

    async def get(self, category_id: int) -> Category | None:
        row = await self._session.get(CategoryRow, category_id)
        return _category_to_domain(row) if row is not None else None

    async def list_rows(self, type_: ResourceType) -> list[CategoryRow]:
        return list(
            (
                await self._session.execute(
                    select(CategoryRow)
                    .where(CategoryRow.type == type_.value)
                    .order_by(CategoryRow.sort, CategoryRow.name, CategoryRow.id)
                )
            )
            .scalars()
            .all()
        )

    async def list_all_rows(self) -> list[CategoryRow]:
        return list(
            (
                await self._session.execute(
                    select(CategoryRow).order_by(CategoryRow.type, CategoryRow.sort, CategoryRow.name)
                )
            )
            .scalars()
            .all()
        )

    async def descendant_ids(self, category_ids: list[int]) -> list[int]:
        """返回节点自身及全部后代；按去重顺序。"""
        if not category_ids:
            return []
        rows = await self.list_all_rows()
        children: dict[int | None, list[int]] = {}
        for row in rows:
            children.setdefault(row.parent_id, []).append(row.id)
        out: list[int] = []
        seen: set[int] = set()
        stack = list(category_ids)
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            out.append(current)
            stack.extend(children.get(current, []))
        return out

    async def counts(self, type_: ResourceType, *, include_private: bool = True) -> dict[int, int]:
        """每个节点（含后代）的去重 active 资源数。"""
        sql = text("""
            WITH RECURSIVE tree(ancestor_id, id) AS (
              SELECT id, id FROM categories WHERE type = :type
              UNION ALL
              SELECT tree.ancestor_id, child.id
              FROM categories child
              JOIN tree ON child.parent_id = tree.id
            )
            SELECT tree.ancestor_id, COUNT(DISTINCT rc.resource_id)
            FROM tree
            JOIN resource_categories rc ON rc.category_id = tree.id
            JOIN resources r ON r.id = rc.resource_id
            WHERE r.status = 'active'
              AND (
                :include_private
                OR (
                  r.private = 0
                  AND NOT EXISTS (
                    WITH RECURSIVE category_ancestors(id, parent_id, private) AS (
                      SELECT c.id, c.parent_id, c.private
                      FROM resource_categories rc
                      JOIN categories c ON c.id = rc.category_id
                      WHERE rc.resource_id = r.id
                      UNION ALL
                      SELECT p.id, p.parent_id, p.private
                      FROM categories p
                      JOIN category_ancestors a ON p.id = a.parent_id
                    )
                    SELECT 1 FROM category_ancestors WHERE private = 1
                  )
                )
              )
            GROUP BY tree.ancestor_id
        """)
        rows = (
            await self._session.execute(
                sql, {"type": type_.value, "include_private": include_private}
            )
        ).all()
        return {int(row[0]): int(row[1]) for row in rows}

    async def create(
        self,
        type_: ResourceType,
        parent_id: int | None,
        name: str,
        sort: int = 0,
        private: bool = False,
    ) -> Category:
        row = CategoryRow(
            type=type_.value,
            parent_id=parent_id,
            name=name.strip(),
            sort=sort,
            private=int(private),
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return _category_to_domain(row)

    async def update(
        self,
        category_id: int,
        *,
        name: str | None,
        parent_id: int | None,
        sort: int | None,
        private: bool | None = None,
        update_parent: bool = False,
    ) -> Category | None:
        row = await self._session.get(CategoryRow, category_id)
        if row is None:
            return None
        if name is not None:
            row.name = name.strip()
        if update_parent:
            row.parent_id = parent_id
        if sort is not None:
            row.sort = sort
        if private is not None:
            row.private = int(private)
        await self._session.commit()
        await self._session.refresh(row)
        return _category_to_domain(row)

    async def delete(self, category_id: int) -> bool:
        row = await self._session.get(CategoryRow, category_id)
        if row is None:
            return False
        await self._session.delete(row)
        await self._session.commit()
        return True

    async def has_children(self, category_id: int) -> bool:
        return bool(
            await self._session.scalar(
                select(func.count())
                .select_from(CategoryRow)
                .where(CategoryRow.parent_id == category_id)
            )
        )

    async def has_resources(self, category_id: int) -> bool:
        return bool(
            await self._session.scalar(
                select(func.count())
                .select_from(ResourceCategoryRow)
                .where(ResourceCategoryRow.category_id == category_id)
            )
        )

    async def name_exists(
        self, type_: ResourceType, parent_id: int | None, name: str, exclude_id: int | None = None
    ) -> bool:
        stmt = select(CategoryRow.id).where(
            CategoryRow.type == type_.value,
            CategoryRow.parent_id.is_(parent_id)
            if parent_id is None
            else CategoryRow.parent_id == parent_id,
            func.lower(CategoryRow.name) == name.strip().lower(),
        )
        if exclude_id is not None:
            stmt = stmt.where(CategoryRow.id != exclude_id)
        return (await self._session.execute(stmt)).first() is not None

    async def depth(self, category_id: int | None) -> int:
        """根为 1；None 为 0。"""
        depth = 0
        current = category_id
        seen: set[int] = set()
        while current is not None and current not in seen:
            seen.add(current)
            depth += 1
            row = await self._session.get(CategoryRow, current)
            current = row.parent_id if row is not None else None
        return depth

    async def subtree_height(self, category_id: int) -> int:
        """节点自身高度（叶子为 1）。"""
        rows = await self.list_all_rows()
        children: dict[int, list[int]] = {}
        for row in rows:
            if row.parent_id is not None:
                children.setdefault(row.parent_id, []).append(row.id)
        best = 1
        stack: list[tuple[int, int]] = [(category_id, 1)]
        seen: set[int] = set()
        while stack:
            current, height = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            best = max(best, height)
            for child in children.get(current, []):
                stack.append((child, height + 1))
        return best
