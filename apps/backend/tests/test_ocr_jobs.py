"""PDF/小说 OCR 后台任务：成功、部分失败、重复请求、缓存复用、降级与重试。"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.novel_ocr import OcrRequest, ocr_novel
from app.library.api.novels import get_novel
from app.library.application import ocr_jobs
from app.library.application.ocr import MAX_PAGES
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate


class OcrJobTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        ocr_jobs.reset_for_tests()
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name).resolve()
        db = root / 't.db'
        conn = sqlite3.connect(db)
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f'sqlite+aiosqlite:///{db.as_posix()}')
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self._patch = patch.object(ocr_jobs, 'get_session_factory', lambda: self.factory)
        self._patch.start()
        self.pdf = root / 'scan.pdf'
        self.pdf.write_bytes(b'%PDF-1.4 fake scan')
        self.sha = hashlib.sha256(self.pdf.read_bytes()).hexdigest()
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=ResourceType.NOVEL, title='扫描书', status=ResourceStatus.ACTIVE)
            )
            await repo.add_file(
                int(resource.id),
                path=str(self.pdf),
                sha256=self.sha,
                size=self.pdf.stat().st_size,
                format_='pdf',
                role='primary',
                commit=True,
            )
            await session.commit()
            self.rid = int(resource.id)

    async def asyncTearDown(self) -> None:
        self._patch.stop()
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _job(self, params: dict | None = None, *, start: bool = False) -> dict:
        async with self.factory() as session:
            return await ocr_jobs.ensure_job(
                session,
                resource_id=self.rid,
                path=self.pdf,
                sha=self.sha,
                engine=ocr_jobs.ENGINE_RAPIDOCR,
                params=params or {'language': 'chi_sim', 'psm': 3, 'max_pages': MAX_PAGES},
                title='识别',
                start=start,
            )

    async def _run_with(self, fake) -> None:
        with patch.object(ocr_jobs, '_engine', lambda name: fake):
            await ocr_jobs.run_job(self._last_task_id)

    async def test_success_writes_cache_and_reuses_it(self) -> None:
        def fake(path, params, progress):
            progress(1, 3)
            progress(3, 3)
            return ocr_jobs.OcrOutcome(pages=['甲', '乙', '丙'], total_pages=3, truncated=False)

        job = await self._job()
        self._last_task_id = job['task_id']
        self.assertEqual(job['state'], ocr_jobs.tasks.QUEUED)
        await self._run_with(fake)
        async with self.factory() as session:
            state = await ocr_jobs.job_state(session, self._last_task_id)
        self.assertEqual(state['state'], ocr_jobs.tasks.DONE)
        self.assertEqual(state['pages'], ['甲', '乙', '丙'])
        self.assertEqual(state['percent'], 100.0)
        self.assertFalse(state['cached'])
        again = await self._job()
        self.assertEqual(again['state'], ocr_jobs.tasks.DONE)
        self.assertTrue(again['cached'])
        self.assertEqual(again['pages'], ['甲', '乙', '丙'])

    async def test_partial_page_failure_is_not_cached(self) -> None:
        def fake(path, params, progress):
            progress(2, 3)
            return ocr_jobs.OcrOutcome(
                pages=['甲', '', '丙'], total_pages=3, truncated=False, failed_pages=[1]
            )

        job = await self._job()
        self._last_task_id = job['task_id']
        await self._run_with(fake)
        async with self.factory() as session:
            state = await ocr_jobs.job_state(session, self._last_task_id)
            rows = (
                await session.execute(text('SELECT COUNT(*) FROM novel_ocr_cache'))
            ).scalar()
        self.assertEqual(state['state'], ocr_jobs.tasks.DONE)
        self.assertEqual(state['failed_pages'], [1])
        self.assertTrue(state['retryable'])
        self.assertEqual(rows, 0)
        # 失败页结果不进缓存：再请求会重新建任务
        again = await self._job()
        self.assertEqual(again['state'], ocr_jobs.tasks.QUEUED)
        self.assertNotEqual(again['task_id'], self._last_task_id)

    async def test_duplicate_request_reuses_running_task(self) -> None:
        first = await self._job()
        second = await self._job()
        self.assertEqual(first['task_id'], second['task_id'])
        self.assertEqual(second['state'], ocr_jobs.tasks.QUEUED)

    async def test_retry_after_failure(self) -> None:
        job = await self._job()
        self._last_task_id = job['task_id']
        async with self.factory() as session:
            await ocr_jobs.tasks.fail(session, self._last_task_id, 'RapidOCR 崩了')
        async with self.factory() as session:
            failed = await ocr_jobs.job_state(session, self._last_task_id)
        self.assertEqual(failed['state'], ocr_jobs.tasks.FAILED)
        self.assertTrue(failed['retryable'])
        async with self.factory() as session:
            queued = await ocr_jobs.retry_job(session, self._last_task_id, start=False)
        self.assertEqual(queued['state'], ocr_jobs.tasks.QUEUED)
        self.assertIsNone(queued['error'])

        def fake(path, params, progress):
            return ocr_jobs.OcrOutcome(pages=['重试成功'], total_pages=1, truncated=False)

        await self._run_with(fake)
        async with self.factory() as session:
            done = await ocr_jobs.job_state(session, self._last_task_id)
        self.assertEqual(done['state'], ocr_jobs.tasks.DONE)
        self.assertEqual(done['pages'], ['重试成功'])

    async def test_missing_builtin_engine_degrades_with_422(self) -> None:
        with patch('app.library.api.novel_ocr.engine_available', return_value=False):
            async with self.factory() as session:
                with self.assertRaises(HTTPException) as caught:
                    await ocr_novel(OcrRequest(resource_id=self.rid), session)
        self.assertEqual(caught.exception.status_code, 422)
        self.assertIn('RapidOCR', str(caught.exception.detail))
        async with self.factory() as session:
            tasks_rows = (
                await session.execute(text('SELECT COUNT(*) FROM tasks'))
            ).scalar()
        self.assertEqual(tasks_rows, 0)

    async def test_reader_uses_cached_pdf_ocr_without_rerunning(self) -> None:
        from pypdf import PdfWriter

        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        with self.pdf.open('wb') as handle:
            writer.write(handle)
        self.sha = hashlib.sha256(self.pdf.read_bytes()).hexdigest()
        async with self.factory() as session:
            await session.execute(
                text('UPDATE files SET sha256 = :sha WHERE resource_id = :rid'),
                {'sha': self.sha, 'rid': self.rid},
            )
            await session.execute(
                text(
                    'INSERT INTO novel_ocr_cache '
                    '(resource_id, sha256, language, psm, max_pages, text, pages_json, total_pages, truncated) '
                    "VALUES (:rid, :sha, 'pdf-image', 0, 200, :text, :pages, 1, 0)"
                ),
                {
                    'rid': self.rid,
                    'sha': self.sha,
                    'text': '第一页正文',
                    'pages': json.dumps(['第一页正文']),
                },
            )
            await session.commit()
        with patch.object(ocr_jobs, '_spawn', lambda task_id: None):
            async with self.factory() as session:
                book = await get_novel(self.rid, session)
        self.assertEqual([chapter.content for chapter in book.chapters], ['第一页正文'])
        self.assertIsNotNone(book.ocr)
        self.assertTrue(book.ocr.cached)
        self.assertEqual(book.ocr.state, 'done')


if __name__ == '__main__':
    unittest.main()
