"""OCR 任务失败/中断原因落库（F8 残留）：重启后仍能读到原因与可重试性。

这里用「清空进程内存 + 新建会话」模拟进程重启：`ocr_jobs.reset_for_tests()` 之后
`_partial`/`_computed` 都没了，只剩 `tasks` 表里的那一行。
"""

from __future__ import annotations

import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.application import ocr_jobs
from app.library.application.ocr import MAX_PAGES
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate


class OcrFailurePersistenceTests(unittest.IsolatedAsyncioTestCase):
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
        ocr_jobs.reset_for_tests()

    async def _new_task(self) -> str:
        async with self.factory() as session:
            job = await ocr_jobs.ensure_job(
                session,
                resource_id=self.rid,
                path=self.pdf,
                sha=self.sha,
                engine=ocr_jobs.ENGINE_TESSERACT,
                params={'language': 'chi_sim', 'psm': 3, 'max_pages': MAX_PAGES},
                title='识别',
                start=False,
            )
        return str(job['task_id'])

    async def _run(self, task_id: str, fake) -> None:
        with patch.object(ocr_jobs, '_engine', lambda name: fake):
            await ocr_jobs.run_job(task_id)

    def _restart(self) -> None:
        """模拟进程重启：内存全丢，只剩数据库。"""
        ocr_jobs.reset_for_tests()

    async def test_failed_reason_survives_restart(self) -> None:
        task_id = await self._new_task()

        def boom(path, params, progress):
            raise RuntimeError('tesseract 崩了：找不到语言包')

        await self._run(task_id, boom)
        self._restart()

        async with self.factory() as session:
            state = await ocr_jobs.job_state(session, task_id)
        self.assertEqual(state['state'], ocr_jobs.tasks.FAILED)
        self.assertIn('tesseract 崩了', state['error'])
        self.assertIn('RuntimeError', state['error'])  # 类型也在，便于排查
        self.assertTrue(state['retryable'])

    async def test_partial_page_failure_reason_survives_restart(self) -> None:
        task_id = await self._new_task()

        def partial(path, params, progress):
            progress(2, 3)
            return ocr_jobs.OcrOutcome(
                pages=['甲', '', '丙'], total_pages=3, truncated=False, failed_pages=[1]
            )

        await self._run(task_id, partial)
        async with self.factory() as session:
            fresh = await ocr_jobs.job_state(session, task_id)
        self.assertEqual(fresh['state'], ocr_jobs.tasks.DONE)
        self.assertEqual(fresh['failed_pages'], [1])
        self.assertIn('部分页识别失败', fresh['error'])

        self._restart()
        async with self.factory() as session:
            restarted = await ocr_jobs.job_state(session, task_id)
        # 内存里的部分结果没了（pages 为空），但原因与「可重试」都还在
        self.assertEqual(restarted['state'], ocr_jobs.tasks.DONE)
        self.assertIsNone(restarted['pages'])
        self.assertIn('部分页识别失败', restarted['error'])
        self.assertTrue(restarted['retryable'])

    async def test_recover_on_startup_writes_interrupted_reason(self) -> None:
        task_id = await self._new_task()
        async with self.factory() as session:
            await ocr_jobs.tasks.start(session, task_id)
            await ocr_jobs.tasks.recover_on_startup(session)
        self._restart()

        async with self.factory() as session:
            state = await ocr_jobs.job_state(session, task_id)
        self.assertEqual(state['state'], ocr_jobs.tasks.INTERRUPTED)
        self.assertEqual(state['error'], ocr_jobs.tasks.INTERRUPTED_REASON)
        self.assertTrue(state['retryable'])

    async def test_recovery_keeps_existing_failure_reason(self) -> None:
        task_id = await self._new_task()
        async with self.factory() as session:
            await ocr_jobs.tasks.fail(session, task_id, '原来的失败原因')
            await ocr_jobs.tasks.recover_on_startup(session)
        async with self.factory() as session:
            state = await ocr_jobs.job_state(session, task_id)
        self.assertEqual(state['state'], ocr_jobs.tasks.FAILED)
        self.assertEqual(state['error'], '原来的失败原因')

    async def test_retry_after_restart_clears_reason(self) -> None:
        task_id = await self._new_task()

        def boom(path, params, progress):
            raise RuntimeError('第一次失败')

        await self._run(task_id, boom)
        self._restart()
        async with self.factory() as session:
            queued = await ocr_jobs.retry_job(session, task_id, start=False)
        self.assertIsNotNone(queued)
        self.assertEqual(queued['state'], ocr_jobs.tasks.QUEUED)
        self.assertIsNone(queued['error'])
        self.assertFalse(queued['retryable'])

    async def test_note_error_keeps_state(self) -> None:
        task_id = await self._new_task()
        async with self.factory() as session:
            await ocr_jobs.tasks.start(session, task_id)
            await ocr_jobs.tasks.note_error(session, task_id, '只是备注，不改状态')
            row = (
                await session.execute(
                    text('SELECT state, error FROM tasks WHERE id = :id'), {'id': task_id}
                )
            ).first()
        self.assertEqual(row[0], ocr_jobs.tasks.RUNNING)
        self.assertEqual(row[1], '只是备注，不改状态')

    async def test_partial_failure_done_row_can_be_requeued(self) -> None:
        """done + error 的行必须能真正重排：判据统一前 requeue 的 WHERE 不含 done。"""
        task_id = await self._new_task()

        def partial(path, params, progress):
            progress(2, 3)
            return ocr_jobs.OcrOutcome(
                pages=['甲', '', '丙'], total_pages=3, truncated=False, failed_pages=[1]
            )

        await self._run(task_id, partial)
        self._restart()
        async with self.factory() as session:
            retried = await ocr_jobs.retry_job(session, task_id, start=False)
            row = (
                await session.execute(
                    text('SELECT state, error, done, total, percent FROM tasks WHERE id = :id'),
                    {'id': task_id},
                )
            ).first()
        self.assertIsNotNone(retried)
        self.assertEqual(retried['state'], ocr_jobs.tasks.QUEUED)
        self.assertIsNone(retried['error'])
        self.assertFalse(retried['retryable'])
        self.assertEqual(tuple(row), (ocr_jobs.tasks.QUEUED, None, 0, 0, 0))

    async def test_retryable_predicate_matches_requeue_for_every_state(self) -> None:
        """is_retryable（读）与 requeue（写）对同一批状态必须同结论。"""
        cases = [
            (ocr_jobs.tasks.FAILED, '错误', True),
            (ocr_jobs.tasks.INTERRUPTED, ocr_jobs.tasks.INTERRUPTED_REASON, True),
            (ocr_jobs.tasks.CANCELLED, '已取消', True),
            (ocr_jobs.tasks.DONE, None, False),
            (ocr_jobs.tasks.DONE, '部分页识别失败：1/3 页（第 2 页）', True),
        ]
        for state, error, expected in cases:
            task_id = await self._new_task()
            async with self.factory() as session:
                await session.execute(
                    text('UPDATE tasks SET state = :state, error = :error WHERE id = :id'),
                    {'state': state, 'error': error, 'id': task_id},
                )
                await session.commit()
                row = (
                    await session.execute(
                        text('SELECT state, error FROM tasks WHERE id = :id'), {'id': task_id}
                    )
                ).first()
                readable = ocr_jobs.tasks.is_retryable(
                    row[0], row[1], kind=ocr_jobs.tasks.KIND_OCR_TEXT
                )
                requeued = await ocr_jobs.tasks.requeue(
                    session, task_id, ocr_jobs.tasks.KIND_OCR_TEXT
                )
            with self.subTest(state=state, error=error):
                self.assertEqual(readable, expected)
                self.assertEqual(requeued, expected)
