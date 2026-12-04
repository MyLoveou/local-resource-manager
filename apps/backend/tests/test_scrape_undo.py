"""刮削可撤销：只恢复仍未被手改的标题/简介，并按作品或季隔离。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.scrape.application.text_undo import remember, snapshot, undo
from app.shared.db.migrations import migrate


class ScrapeTextUndoTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.db_path = self.root / "t.db"
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _resource(self, type_: ResourceType, title: str = "原标题", synopsis: str = "原简介") -> int:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=type_, title=title, synopsis=synopsis, status=ResourceStatus.ACTIVE)
            )
            await repo.add_file(
                resource.id,
                path=str(self.root / "f.bin"),
                sha256="0" * 64,
                size=1,
                format_="bin",
                role="primary",
            )
            await session.commit()
            assert resource.id is not None
            return resource.id

    async def test_undo_restores_title_and_synopsis(self) -> None:
        rid = await self._resource(ResourceType.VIDEO)
        async with self.factory() as session:
            before = await snapshot(session, rid, None)
            await session.execute(text("UPDATE resources SET title='刮削标题', synopsis='刮削简介' WHERE id=:id"), {"id": rid})
            await remember(session, rid, None, before)
            await session.commit()
        async with self.factory() as session:
            result = await undo(session, rid, None)
        self.assertEqual(sorted(result["restored"]), ["synopsis", "title"])
        async with self.factory() as session:
            row = (await session.execute(text("SELECT title, synopsis FROM resources WHERE id=:id"), {"id": rid})).first()
        self.assertEqual(tuple(row), ("原标题", "原简介"))

    async def test_manual_edit_after_scrape_is_kept(self) -> None:
        rid = await self._resource(ResourceType.VIDEO)
        async with self.factory() as session:
            before = await snapshot(session, rid, None)
            await session.execute(text("UPDATE resources SET title='刮削标题', synopsis='刮削简介' WHERE id=:id"), {"id": rid})
            await remember(session, rid, None, before)
            await session.execute(text("UPDATE resources SET title='用户手改' WHERE id=:id"), {"id": rid})
            await session.commit()
        async with self.factory() as session:
            result = await undo(session, rid, None)
        self.assertEqual(result["restored"], ["synopsis"])
        async with self.factory() as session:
            row = (await session.execute(text("SELECT title, synopsis FROM resources WHERE id=:id"), {"id": rid})).first()
        self.assertEqual(tuple(row), ("用户手改", "原简介"))

    async def test_season_undo_does_not_touch_resource(self) -> None:
        rid = await self._resource(ResourceType.ANIME)
        async with self.factory() as session:
            repo = ResourceRepository(session)
            await repo.add_season(rid, 2, sort_index=2)
            await session.execute(text("UPDATE seasons SET title='季标题', synopsis='季简介' WHERE resource_id=:id AND season_number=2"), {"id": rid})
            await session.commit()
            before = await snapshot(session, rid, 2)
            await session.execute(text("UPDATE seasons SET title='新季标题', synopsis='新季简介' WHERE resource_id=:id AND season_number=2"), {"id": rid})
            await remember(session, rid, 2, before)
            await session.commit()
        async with self.factory() as session:
            result = await undo(session, rid, 2)
        self.assertEqual(sorted(result["restored"]), ["synopsis", "title"])
        async with self.factory() as session:
            resource = (await session.execute(text("SELECT title, synopsis FROM resources WHERE id=:id"), {"id": rid})).first()
            season = (await session.execute(text("SELECT title, synopsis FROM seasons WHERE resource_id=:id AND season_number=2"), {"id": rid})).first()
        self.assertEqual(tuple(season), ("季标题", "季简介"))
        self.assertEqual(tuple(resource), ("原标题", "原简介"))

    async def test_undo_without_snapshot_returns_empty(self) -> None:
        rid = await self._resource(ResourceType.VIDEO)
        async with self.factory() as session:
            result = await undo(session, rid, None)
        self.assertEqual(result["restored"], [])
