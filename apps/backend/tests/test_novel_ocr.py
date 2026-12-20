"""小说 OCR 接口的入参校验。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.novel_ocr import OcrRequest, get_ocr_engine, ocr_novel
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

    async def test_languages_removed_with_tesseract_are_rejected(self) -> None:
        for language in ('jpn', 'kor', 'chi_tra'):
            with self.subTest(language=language):
                with self.assertRaises(HTTPException) as caught:
                    await ocr_novel(OcrRequest(resource_id=self.rid, language=language), None)  # type: ignore[arg-type]
                self.assertEqual(caught.exception.status_code, 422)

    async def test_engine_reports_builtin_rapidocr(self) -> None:
        engine = await get_ocr_engine()
        self.assertTrue(engine.installed)
        self.assertIn('RapidOCR', engine.version or '')
        self.assertIsNone(engine.path)
        self.assertEqual(engine.download_url, '')
        self.assertEqual(set(engine.languages), {'chi_sim', 'eng'})
        self.assertNotIn('tesseract', (engine.version or '').lower())

    async def test_engine_missing_reports_not_installed_without_download(self) -> None:
        with patch('app.library.api.novel_ocr.engine_available', return_value=False):
            engine = await get_ocr_engine()
        self.assertFalse(engine.installed)
        self.assertEqual(engine.languages, [])
        self.assertEqual(engine.download_url, '')

    async def test_missing_builtin_engine_rejects_before_creating_task(self) -> None:
        root = Path(self._tmp.name).resolve()
        book = root / 'book.txt'
        book.write_text('hello', encoding='utf-8')
        async with self.factory() as session:
            await session.execute(
                text(
                    'INSERT INTO files (resource_id, path, role, size, format) '
                    "VALUES (:rid, :path, 'primary', 5, 'txt')"
                ),
                {'rid': self.rid, 'path': str(book)},
            )
            await session.commit()
        with patch('app.library.api.novel_ocr.engine_available', return_value=False):
            async with self.factory() as session:
                with self.assertRaises(HTTPException) as caught:
                    await ocr_novel(OcrRequest(resource_id=self.rid), session)
        self.assertEqual(caught.exception.status_code, 422)
        self.assertIn('RapidOCR', str(caught.exception.detail))
        async with self.factory() as session:
            count = (await session.execute(text('SELECT COUNT(*) FROM tasks'))).scalar()
        self.assertEqual(count, 0)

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

    async def test_returns_cached_result_without_running_ocr(self) -> None:
        import hashlib
        import json

        root = Path(self._tmp.name).resolve()
        book = root / 'book.txt'
        book.write_text('hello', encoding='utf-8')
        sha = hashlib.sha256(book.read_bytes()).hexdigest()
        async with self.factory() as session:
            await session.execute(
                text(
                    'INSERT INTO files (resource_id, path, role, size, format, sha256) '
                    "VALUES (:rid, :path, 'primary', 5, 'txt', :sha)"
                ),
                {'rid': self.rid, 'path': str(book), 'sha': sha},
            )
            await session.execute(
                text(
                    'INSERT INTO novel_ocr_cache '
                    '(resource_id, sha256, language, psm, max_pages, text, pages_json, total_pages, truncated) '
                    "VALUES (:rid, :sha, 'chi_sim', 3, 50, 'cached text', :pages, 1, 0)"
                ),
                {'rid': self.rid, 'sha': sha, 'pages': json.dumps(['cached text'])},
            )
            await session.commit()
            result = await ocr_novel(OcrRequest(resource_id=self.rid), session)
        self.assertTrue(result.cached)
        self.assertEqual(result.text, 'cached text')
        self.assertEqual(result.pages[0].text, 'cached text')
