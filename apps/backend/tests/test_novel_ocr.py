"""小说 OCR 接口的入参校验。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.novel_ocr import OcrRequest, ocr_novel
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate


class NovelOcrRequestTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name).resolve()
        db = root / 't.db'
        conn = sqlite3.connect(db)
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
            self.video_id = (
                await ResourceRepository(session).create(
                    Resource(type=ResourceType.VIDEO, title='clip', status=ResourceStatus.ACTIVE)
                )
            ).id
            video_path = root / 'clip.mp4'
            video_path.write_bytes(b'x')
            await session.execute(
                text(
                    'INSERT INTO files (resource_id, path, role, size, format) '
                    "VALUES (:rid, :path, 'primary', 1, 'mp4')"
                ),
                {'rid': self.video_id, 'path': str(video_path)},
            )
            await session.commit()

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def test_unsupported_language(self) -> None:
        with self.assertRaises(HTTPException) as caught:
            await ocr_novel(OcrRequest(resource_id=self.rid, language='xx'), None)  # type: ignore[arg-type]
        self.assertEqual(caught.exception.status_code, 422)

    async def test_missing_primary_file(self) -> None:
        async with self.factory() as session:
            with self.assertRaises(HTTPException) as caught:
                await ocr_novel(OcrRequest(resource_id=self.rid), session)
        self.assertEqual(caught.exception.status_code, 404)

    async def test_rejects_non_novel(self) -> None:
        async with self.factory() as session:
            with self.assertRaises(HTTPException) as caught:
                await ocr_novel(OcrRequest(resource_id=self.video_id), session)
        self.assertEqual(caught.exception.status_code, 422)
