"""小说批注与 OCR 探测 API。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.novel_annotations import (
    AnnotationIn,
    AnnotationPatch,
    create_annotation,
    delete_annotation,
    list_annotations,
    update_annotation,
)
from app.library.api.novel_ocr import get_ocr_engine
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate


class NovelAnnotationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name).resolve()
        db = root / 't.db'
        conn = sqlite3.connect(db)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f'sqlite+aiosqlite:///{db.as_posix()}')
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.factory() as session:
            self.rid = (
                await ResourceRepository(session).create(
                    Resource(type=ResourceType.NOVEL, title='book', status=ResourceStatus.ACTIVE)
                )
            ).id

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def test_create_list_update_and_delete(self) -> None:
        async with self.factory() as session:
            created = await create_annotation(
                self.rid,
                AnnotationIn(
                    chapter_index=1,
                    paragraph_index=2,
                    start_offset=3,
                    end_offset=8,
                    text='important',
                    note='remember',
                    color='blue',
                ),
                session,
            )
        self.assertEqual(created.text, 'important')
        self.assertEqual(created.color, 'blue')
        async with self.factory() as session:
            rows = await list_annotations(self.rid, session)
            self.assertEqual(len(rows), 1)
            updated = await update_annotation(
                self.rid, created.id, AnnotationPatch(note='later', color='green'), session
            )
        self.assertEqual(updated.note, 'later')
        async with self.factory() as session:
            await delete_annotation(self.rid, created.id, session)
            self.assertEqual(await list_annotations(self.rid, session), [])

    async def test_rejects_empty_and_bad_range(self) -> None:
        async with self.factory() as session:
            with self.assertRaises(Exception) as empty:
                await create_annotation(
                    self.rid,
                    AnnotationIn(text='   ', start_offset=0, end_offset=2),
                    session,
                )
            self.assertEqual(getattr(empty.exception, 'status_code', None), 422)
            with self.assertRaises(Exception) as bad:
                await create_annotation(
                    self.rid,
                    AnnotationIn(text='x', start_offset=5, end_offset=5),
                    session,
                )
            self.assertEqual(getattr(bad.exception, 'status_code', None), 422)

    async def test_ocr_engine_returns_shape(self) -> None:
        engine = await get_ocr_engine()
        self.assertTrue(engine.installed)
        self.assertIn('RapidOCR', engine.version or '')
        self.assertEqual(engine.download_url, '')
        self.assertIsNone(engine.path)
        self.assertEqual(set(engine.languages), {'chi_sim', 'eng'})
