"""漫画阅读接口：页顺序与阅读进度。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.comics import (
    ComicBookmarkIn,
    ComicChapterIn,
    ComicProgressIn,
    create_comic_chapter,
    delete_comic_bookmark,
    delete_comic_chapter,
    delete_comic_progress,
    list_comic_bookmarks,
    list_comic_chapters,
    put_comic_progress,
    read_comic,
    upsert_comic_bookmark,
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

    async def test_bookmark_roundtrip_and_upsert(self) -> None:
        rid = await self._comic()
        async with self.factory() as session:
            created = await upsert_comic_bookmark(
                rid,
                ComicBookmarkIn(page=1, note='  转折点  '),
                session,
            )
            self.assertEqual(created.page, 1)
            self.assertEqual(created.note, '转折点')
            updated = await upsert_comic_bookmark(
                rid,
                ComicBookmarkIn(page=1, note='重看'),
                session,
            )
            self.assertEqual(updated.id, created.id)
            self.assertEqual(updated.note, '重看')
            book = await read_comic(rid, session)
            self.assertEqual([item.page for item in book.bookmarks], [1])
            listed = await list_comic_bookmarks(rid, session)
            self.assertEqual(listed[0].note, '重看')

    async def test_removes_bookmark(self) -> None:
        rid = await self._comic()
        async with self.factory() as session:
            created = await upsert_comic_bookmark(
                rid,
                ComicBookmarkIn(page=2),
                session,
            )
            await delete_comic_bookmark(rid, created.id, session)
            self.assertEqual(await list_comic_bookmarks(rid, session), [])

    async def test_bookmark_page_is_bounded(self) -> None:
        rid = await self._comic()
        async with self.factory() as session:
            with self.assertRaises(Exception) as caught:
                await upsert_comic_bookmark(rid, ComicBookmarkIn(page=9), session)
        self.assertEqual(getattr(caught.exception, 'status_code', None), 422)

    async def test_chapter_roundtrip_and_book_payload(self) -> None:
        rid = await self._comic(pages=5)
        async with self.factory() as session:
            created = await create_comic_chapter(
                rid,
                ComicChapterIn(title=' 第一话 ', start_page=0, end_page=2, volume=2),
                session,
            )
            self.assertEqual(created.title, '第一话')
            self.assertEqual(created.volume, 2)
            book = await read_comic(rid, session)
            self.assertEqual(
                [(c.start_page, c.end_page, c.volume) for c in book.chapters],
                [(0, 2, 2)],
            )
            listed = await list_comic_chapters(rid, session)
            self.assertEqual(listed[0].id, created.id)
            await delete_comic_chapter(rid, created.id, session)
            self.assertEqual(await list_comic_chapters(rid, session), [])

    async def test_chapter_rejects_overlap_and_bad_range(self) -> None:
        rid = await self._comic(pages=5)
        async with self.factory() as session:
            await create_comic_chapter(
                rid, ComicChapterIn(title='第一话', start_page=0, end_page=2), session
            )
            with self.assertRaises(Exception) as overlap:
                await create_comic_chapter(
                    rid, ComicChapterIn(title='重叠', start_page=2, end_page=3), session
                )
            self.assertEqual(getattr(overlap.exception, 'status_code', None), 422)
            with self.assertRaises(Exception) as reversed_range:
                await create_comic_chapter(
                    rid, ComicChapterIn(title='反向', start_page=4, end_page=3), session
                )
            self.assertEqual(getattr(reversed_range.exception, 'status_code', None), 422)
            with self.assertRaises(Exception) as out_of_bounds:
                await create_comic_chapter(
                    rid, ComicChapterIn(title='越界', start_page=3, end_page=9), session
                )
            self.assertEqual(getattr(out_of_bounds.exception, 'status_code', None), 422)
