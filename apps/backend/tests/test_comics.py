"""漫画阅读接口：页顺序与阅读进度。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.comics import (
    ComicProgressIn,
    delete_comic_progress,
    put_comic_progress,
    read_comic,
)
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate


class ComicApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        db = self.root / 't.db'
        conn = sqlite3.connect(db)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f'sqlite+aiosqlite:///{db.as_posix()}')
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _comic(self, pages: int = 3, type_: ResourceType = ResourceType.COMIC) -> int:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=type_, title='测试漫画', status=ResourceStatus.ACTIVE)
            )
            rid = int(resource.id)
            for index in range(pages):
                path = self.root / f'p{index}.jpg'
                path.write_bytes(b'jpg')
                await repo.add_file(
                    rid,
                    path=str(path),
                    sha256=None,
                    size=path.stat().st_size,
                    format_='jpg',
                    role='primary' if index == 0 else 'page',
                    commit=False,
                )
            await session.commit()
            return rid

    async def test_reads_pages_in_file_order(self) -> None:
        rid = await self._comic()
        async with self.factory() as session:
            book = await read_comic(rid, session)
        self.assertEqual(book.resource_id, rid)
        self.assertEqual(book.title, '测试漫画')
        self.assertEqual([page.index for page in book.pages], [0, 1, 2])
        self.assertEqual(book.progress.current_page, 0)
        self.assertFalse(book.progress.completed)

    async def test_progress_roundtrip_and_completion(self) -> None:
        rid = await self._comic()
        async with self.factory() as session:
            saved = await put_comic_progress(rid, ComicProgressIn(page=1), session)
            self.assertEqual(saved.current_page, 1)
            self.assertFalse(saved.completed)
            book = await read_comic(rid, session)
            self.assertEqual(book.progress.current_page, 1)
            done = await put_comic_progress(rid, ComicProgressIn(page=2), session)
            self.assertTrue(done.completed)

    async def test_progress_page_is_bounded(self) -> None:
        rid = await self._comic()
        async with self.factory() as session:
            with self.assertRaises(Exception) as caught:
                await put_comic_progress(rid, ComicProgressIn(page=9), session)
        self.assertEqual(getattr(caught.exception, 'status_code', None), 422)

    async def test_clears_progress(self) -> None:
        rid = await self._comic()
        async with self.factory() as session:
            await put_comic_progress(rid, ComicProgressIn(page=2), session)
            await delete_comic_progress(rid, session)
            book = await read_comic(rid, session)
        self.assertEqual(book.progress.current_page, 0)
        self.assertFalse(book.progress.completed)

    async def test_rejects_non_comic(self) -> None:
        rid = await self._comic(type_=ResourceType.VIDEO)
        async with self.factory() as session:
            with self.assertRaises(Exception) as caught:
                await read_comic(rid, session)
        self.assertEqual(getattr(caught.exception, 'status_code', None), 422)
