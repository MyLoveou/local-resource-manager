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
