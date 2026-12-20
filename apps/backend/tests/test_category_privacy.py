"""分类隐私：锁定隐藏整棵子树，解锁恢复。"""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.application.import_service import ImportService
from app.library.application.schemas import ResourcePatch, ResourceSortField
from app.library.application.use_cases import CategoryService, LibraryQueryService
from app.library.domain.models import ResourceStatus, ResourceType
from app.library.infrastructure import privacy_gate
from app.library.infrastructure.import_job_store import ImportJobState
from app.library.infrastructure.orm import (
    CategoryRow,
    ResourceCategoryRow,
    ResourceRow,
)
from app.library.infrastructure.repositories import (
    CategoryRepository,
    ResourceRepository,
    SavedViewRepository,
    TaskSummaryRepository,
)
from app.shared.db.migrations import migrate
from app.shared.fs.file_ops import FileOps


class CategoryPrivacyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        privacy_gate.lock()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.db_path = self.root / "t.db"
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.store = self.root / "library"
        self.ops = FileOps()

    async def asyncTearDown(self) -> None:
        privacy_gate.lock()
        await self.engine.dispose()
        self._tmp.cleanup()

    def _png(self, name: str, seed: int = 0) -> Path:
        path = self.root / f"{Path(name).stem}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        color = ((seed * 61) % 256, (seed * 89) % 256, (seed * 31) % 256)
        Image.new("RGB", (8, 8), color).save(path, format="PNG")
        return path

    async def _import_image(self, session, name: str, seed: int = 0) -> int:
        repo = ResourceRepository(session)
        job = ImportJobState(id=f"j-{name}-{seed}")
        await ImportService(repo, store_root=self.store, file_ops=self.ops).run(
            job, ResourceType.IMAGE, "file", [str(self._png(name, seed))]
        )
        items = await repo.list(ResourceType.IMAGE, None, 10, 0, "desc")
        assert items[0].id is not None
        return items[0].id

    def _categories(self, session) -> CategoryService:
        return CategoryService(CategoryRepository(session), SavedViewRepository(session))

    def _query(self, session) -> LibraryQueryService:
        return LibraryQueryService(
            ResourceRepository(session),
            TaskSummaryRepository(session),
            file_ops=self.ops,
            store_root=self.store,
        )

    async def _page(self, session):
        return await LibraryQueryService(
            ResourceRepository(session),
            TaskSummaryRepository(session),
            file_ops=self.ops,
            store_root=self.store,
        ).list_page(
            ResourceType.IMAGE,
            ResourceStatus.ACTIVE,
            50,
            0,
            ResourceSortField.CREATED_AT,
            "desc",
        )

    async def test_private_category_hides_subtree_and_resources_when_locked(self) -> None:
        async with self.factory() as session:
            hidden = await self._import_image(session, "hidden.png", 1)
            visible = await self._import_image(session, "visible.png", 2)
            categories = self._categories(session)
            root = await categories.create(ResourceType.IMAGE, None, "私密", 0, private=True)
            child = await categories.create(ResourceType.IMAGE, root.id, "子分类", 0)
            public = await categories.create(ResourceType.IMAGE, None, "公开", 0)
            query = self._query(session)
            await query.patch(hidden, ResourcePatch(category_ids=[child.id]))
            await query.patch(visible, ResourcePatch(category_ids=[public.id]))

            locked_tree = await categories.tree(ResourceType.IMAGE, include_private=False)
            self.assertEqual([node.name for node in locked_tree], ["公开"])
            locked_page = await self._page(session)
            self.assertEqual({item.id for item in locked_page.items}, {visible})
            self.assertEqual(locked_page.total, 1)

            privacy_gate.unlock()
            unlocked_tree = await categories.tree(ResourceType.IMAGE, include_private=True)
            self.assertEqual({node.name for node in unlocked_tree}, {"私密", "公开"})
            private_node = next(node for node in unlocked_tree if node.name == "私密")
            self.assertTrue(private_node.private)
            self.assertEqual(private_node.children[0].name, "子分类")
            unlocked_page = await self._page(session)
            self.assertEqual({item.id for item in unlocked_page.items}, {hidden, visible})

    async def test_update_category_privacy_toggles(self) -> None:
        async with self.factory() as session:
            categories = self._categories(session)
            node = await categories.create(ResourceType.IMAGE, None, "稍后隐藏", 0)
            self.assertFalse(node.private)
            updated = await categories.patch(
                node.id, name=None, parent_id=None, update_parent=False, sort=None, private=True
            )
            self.assertTrue(updated.private)
            tree = await categories.tree(ResourceType.IMAGE, include_private=False)
            self.assertEqual(tree, [])
            updated = await categories.patch(
                node.id, name=None, parent_id=None, update_parent=False, sort=None, private=False
            )
            self.assertFalse(updated.private)
            tree = await categories.tree(ResourceType.IMAGE, include_private=True)
            self.assertEqual([item.name for item in tree], ["稍后隐藏"])

    async def test_deep_and_mixed_private_trees_match_recursive_oracle(self) -> None:
        """隐私过滤改为一次物化后，多层/混合分类树与旧递归语义逐条一致。"""
        privacy_gate.lock()
        try:
            async with self.factory() as session:
                session.add_all([
                    CategoryRow(id=1, type="image", name="公开根"),
                    CategoryRow(id=2, type="image", parent_id=1, name="公开子"),
                    CategoryRow(id=3, type="image", name="隐私根", private=1),
                    CategoryRow(id=4, type="image", parent_id=3, name="隐私子"),
                    CategoryRow(id=5, type="image", parent_id=4, name="隐私孙"),
                    CategoryRow(id=6, type="image", name="普通根"),
                    CategoryRow(id=7, type="image", parent_id=6, name="中段隐私", private=1),
                    CategoryRow(id=8, type="image", parent_id=7, name="隐私下"),
                ])
                for i in range(1, 12):
                    ts = f"2026-01-01 00:00:{i:02d}"
                    session.add(ResourceRow(
                        id=i, type="image", title=f"resource {i}", status="active",
                        created_at=ts, updated_at=ts, private=1 if i == 10 else 0,
                    ))
                session.add_all([
                    ResourceCategoryRow(resource_id=2, category_id=2),
                    ResourceCategoryRow(resource_id=3, category_id=5),
                    ResourceCategoryRow(resource_id=4, category_id=3),
                    ResourceCategoryRow(resource_id=5, category_id=6),
                    ResourceCategoryRow(resource_id=6, category_id=7),
                    ResourceCategoryRow(resource_id=7, category_id=8),
                    ResourceCategoryRow(resource_id=8, category_id=1),
                    ResourceCategoryRow(resource_id=8, category_id=5),
                    ResourceCategoryRow(resource_id=9, category_id=2),
                    ResourceCategoryRow(resource_id=9, category_id=8),
                    ResourceCategoryRow(resource_id=11, category_id=4),
                    ResourceCategoryRow(resource_id=11, category_id=2),
                ])
                await session.commit()

                svc = self._query(session)
                visible = {1, 2, 5}
                page = await svc.list_page(
                    ResourceType.IMAGE, ResourceStatus.ACTIVE, 50, 0,
                    ResourceSortField.CREATED_AT, "desc", include_total=True,
                )
                self.assertEqual({item.id for item in page.items}, visible)
                self.assertEqual(page.total, 3)

                searched = await svc.list_page(
                    ResourceType.IMAGE, ResourceStatus.ACTIVE, 50, 0,
                    ResourceSortField.CREATED_AT, "desc", q="resource", include_total=True,
                )
                self.assertEqual({item.id for item in searched.items}, visible)
                self.assertEqual(searched.total, 3)

                privacy_gate.unlock()
                unlocked = await svc.list_page(
                    ResourceType.IMAGE, ResourceStatus.ACTIVE, 50, 0,
                    ResourceSortField.CREATED_AT, "desc", include_total=True,
                )
                self.assertEqual({item.id for item in unlocked.items}, set(range(1, 12)))
                self.assertEqual(unlocked.total, 11)
                unlocked_search = await svc.list_page(
                    ResourceType.IMAGE, ResourceStatus.ACTIVE, 50, 0,
                    ResourceSortField.CREATED_AT, "desc", q="resource", include_total=True,
                )
                self.assertEqual({item.id for item in unlocked_search.items}, set(range(1, 12)))
                self.assertEqual(unlocked_search.total, 11)
        finally:
            privacy_gate.lock()
