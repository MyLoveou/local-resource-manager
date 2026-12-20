"""统一任务表：落库、去重、中断恢复、清理。"""

from __future__ import annotations

import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from unittest.mock import AsyncMock, patch

from app.ai.application.jobs import JobManager
from app.library.api import imports as import_api
from app.library.application.schemas import ImportCreate
from app.library.infrastructure.import_job_store import ImportJobStore
from app.scrape.application.task_recovery import claim_task, reconcile_tasks, retry_failed_task
from app.scrape.infrastructure.repo import ScrapeRepository
from app.shared import tasks
from app.shared.db.migrations import migrate
from app.tasks_api import router as task_api


class TasksTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name).resolve()
        self.db_path = root / "t.db"
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def test_create_and_finish(self) -> None:
        async with self.factory() as session:
            task_id = await tasks.create(
                session, kind=tasks.KIND_SCRAPE, title="刮削", total=10
            )
            self.assertIsNotNone(task_id)
            await tasks.start(session, task_id)
            await tasks.progress(session, task_id, done=5, percent=50)
            await tasks.finish(session, task_id)
            rows = await tasks.list_tasks(session)
            row = rows[0]
            self.assertEqual(row["state"], tasks.DONE)
            self.assertEqual(row["percent"], 100)
            self.assertEqual(row["attempts"], 1)

    async def test_active_duplicate_is_rejected(self) -> None:
        async with self.factory() as session:
            first = await tasks.create(
                session, kind=tasks.KIND_SCRAPE, title="a", dedupe_key="scrape:1:x"
            )
            second = await tasks.create(
                session, kind=tasks.KIND_SCRAPE, title="b", dedupe_key="scrape:1:x"
            )
            self.assertIsNotNone(first)
            self.assertIsNone(second)

    async def test_active_view_includes_ai_and_cancel_waits_for_import_boundary(self) -> None:
        imports = ImportJobStore()
        ai = JobManager()
        job = ai.create("ocr", total=4, done=1)
        ai.update(job, status="running")
        async with self.factory() as session:
            task_id = await tasks.create(session, kind=tasks.KIND_IMPORT, title="images")
            await tasks.start(session, task_id)
            current = await imports.create_if_idle()
            current.task_id = task_id
            current.cancel_supported = True
            imports.mark_running(current)
            with patch.object(task_api, "job_store", imports), patch("app.tasks_api.ai_activity.jobs", ai):
                result = await task_api.list_tasks(active=True, session=session)
                self.assertEqual({row.kind for row in result.items}, {"import", "ai_ocr"})
                self.assertEqual(next(row for row in result.items if row.kind == "ai_ocr").percent, 25)
                response = await task_api.cancel_task(task_id, session)
                self.assertTrue(response.cancel_requested)
                self.assertFalse(response.cancelable)
                self.assertEqual(response.state, tasks.RUNNING)
                await imports.finish(current, cancelled=True)
                await tasks.cancel(session, task_id)
                self.assertEqual(current.status, "cancelled")

    async def test_recovered_scrape_claims_the_original_task_and_retry_requeues_executor(self) -> None:
        async with self.factory() as session:
            await session.execute(tasks.text("INSERT INTO resources(id, type, title) VALUES (1, 'video', 'fixture')"))
            repo = ScrapeRepository(session)
            job = await repo.create_job(1, query="lookup")
            original = await tasks.create(
                session, kind=tasks.KIND_SCRAPE, title="lookup", resource_id=1,
                dedupe_key="scrape:1:lookup",
            )
            await tasks.start(session, original)
            await tasks.recover_on_startup(session)
            await reconcile_tasks(session)
            self.assertEqual(await claim_task(session, job), original)
            job.fail("offline")
            await repo.save_job(job)
            await tasks.fail(session, original, "offline")
            self.assertTrue(await retry_failed_task(session, job.id, original))
            self.assertEqual((await repo.get_job(job.id)).status.value, "queued")
            row, = await tasks.list_tasks(session)
            self.assertEqual((row["id"], row["state"]), (original, tasks.QUEUED))

    async def test_resume_import_keeps_the_durable_task(self) -> None:
        store = ImportJobStore()
        async with self.factory() as session:
            task_id = await tasks.create(session, kind=tasks.KIND_IMPORT, title='test',
                                         payload={'type': 'image', 'sourceKind': 'file', 'paths': [__file__]})
            await tasks.start(session, task_id)
            await tasks.recover_on_startup(session)
            with (patch.object(import_api, 'get_session_factory', return_value=self.factory),
                  patch.object(import_api, 'job_store', store),
                  patch.object(import_api.ImportService, 'run', new_callable=AsyncMock)):
                response = await task_api.retry_task(task_id, session)
                self.assertEqual((response.id, response.state), (task_id, tasks.QUEUED))
                await asyncio.gather(*import_api._import_tasks)
            row, = await tasks.list_tasks(session)
            self.assertEqual((row['id'], row['state'], row['attempts']), (task_id, tasks.DONE, 2))

    async def test_cancelled_import_task_is_cancelled_at_boundary(self) -> None:
        """M2：导入取消在边界落 tasks.cancel，晚到的 finish 不能把它改回 done。"""
        store = ImportJobStore()
        job = await store.create_if_idle()
        assert job is not None
        body = ImportCreate.model_validate(
            {"type": "image", "sourceKind": "file", "paths": [__file__]}
        )

        async def cancel_at_boundary(job, *_args, **_kwargs) -> None:
            job.cancel_requested = True

        with (
            patch.object(import_api, "job_store", store),
            patch.object(import_api, "get_session_factory", return_value=self.factory),
            patch.object(import_api.ImportService, "run", side_effect=cancel_at_boundary),
        ):
            await import_api._execute(job, body)
        self.assertEqual(job.status, "cancelled")
        async with self.factory() as session:
            row, = await tasks.list_tasks(session)
            self.assertEqual(row["state"], tasks.CANCELLED)
            await tasks.finish(session, row["id"])
            row, = await tasks.list_tasks(session)
            self.assertEqual(row["state"], tasks.CANCELLED)

    async def test_finished_task_allows_new_one(self) -> None:
        async with self.factory() as session:
            first = await tasks.create(
                session, kind=tasks.KIND_SCRAPE, title="a", dedupe_key="scrape:1:x"
            )
            await tasks.start(session, first)
            await tasks.finish(session, first)
            second = await tasks.create(
                session, kind=tasks.KIND_SCRAPE, title="b", dedupe_key="scrape:1:x"
            )
            self.assertIsNotNone(second)

    async def test_recover_marks_running_interrupted_and_requeues_scrape(self) -> None:
        async with self.factory() as session:
            scrape = await tasks.create(session, kind=tasks.KIND_SCRAPE, title="s")
            await tasks.start(session, scrape)
            imp = await tasks.create(session, kind=tasks.KIND_IMPORT, title="i")
            await tasks.start(session, imp)

            result = await tasks.recover_on_startup(session)
            self.assertEqual(result["interrupted"], 2)

            rows = {row["kind"]: row for row in await tasks.list_tasks(session)}
            self.assertEqual(rows[tasks.KIND_SCRAPE]["state"], tasks.QUEUED)
            # 导入不自动续跑，等用户点继续
            self.assertEqual(rows[tasks.KIND_IMPORT]["state"], tasks.INTERRUPTED)

    async def test_fail_records_reason(self) -> None:
        async with self.factory() as session:
            task_id = await tasks.create(session, kind=tasks.KIND_IMPORT, title="i")
            await tasks.start(session, task_id)
            await tasks.fail(session, task_id, "搜索超时")
            row = (await tasks.list_tasks(session))[0]
            self.assertEqual(row["state"], tasks.FAILED)
            self.assertIn("超时", row["error"])

    async def test_terminal_task_is_not_overwritten_by_late_transitions(self) -> None:
        """M2：finish/fail/cancel 只能从 queued/running 进入终态，不得覆盖已有终态。"""
        async with self.factory() as session:
            done = await tasks.create(session, kind=tasks.KIND_SCRAPE, title="done")
            await tasks.start(session, done)
            await tasks.finish(session, done)
            await tasks.fail(session, done, "late failure")
            await tasks.cancel(session, done)
            rows = {row["id"]: row for row in await tasks.list_tasks(session)}
            self.assertEqual(rows[done]["state"], tasks.DONE)
            self.assertIsNone(rows[done]["error"])

            cancelled = await tasks.create(
                session, kind=tasks.KIND_IMPORT, title="cancelled"
            )
            await tasks.start(session, cancelled)
            await tasks.cancel(session, cancelled)
            await tasks.finish(session, cancelled)
            await tasks.fail(session, cancelled, "late failure")
            rows = {row["id"]: row for row in await tasks.list_tasks(session)}
            self.assertEqual(rows[cancelled]["state"], tasks.CANCELLED)
            self.assertIsNone(rows[cancelled]["error"])

    async def test_recover_retires_cover_ghost_tasks(self) -> None:
        """M7：无生产者/消费者的 cover 历史行不再入队，直接取消。"""
        async with self.factory() as session:
            running = await tasks.create(session, kind="cover", title="old cover")
            await tasks.start(session, running)
            queued = await tasks.create(session, kind="cover", title="queued cover")
            result = await tasks.recover_on_startup(session)
            rows = {row["id"]: row for row in await tasks.list_tasks(session)}
            self.assertEqual(rows[running]["state"], tasks.CANCELLED)
            self.assertEqual(rows[queued]["state"], tasks.CANCELLED)
            self.assertEqual(result["requeued"], 0)

    async def test_prune_removes_old_terminal_only(self) -> None:
        async with self.factory() as session:
            old = await tasks.create(session, kind=tasks.KIND_IMPORT, title="old")
            await tasks.start(session, old)
            await tasks.finish(session, old)
            await session.execute(
                tasks.text("UPDATE tasks SET finished_at = '2000-01-01 00:00:00'")
            )
            await session.commit()
            alive = await tasks.create(session, kind=tasks.KIND_SCRAPE, title="alive")
            await tasks.start(session, alive)

            removed = await tasks.prune(session, days=7)
            self.assertEqual(removed, 1)
            rows = await tasks.list_tasks(session)
            self.assertEqual([row["id"] for row in rows], [alive])


class RecoveryDedupeTests(unittest.IsolatedAsyncioTestCase):
    """同一 dedupe_key 的多条中断任务，恢复时只能放回一条（否则撞唯一索引）。"""

    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name).resolve()
        self.db_path = root / "t.db"
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def test_duplicate_keys_do_not_crash_recovery(self) -> None:
        async with self.factory() as session:
            # interrupted 不在唯一索引里，历史累积的多条同 key 任务是真实场景
            for index in range(3):
                await session.execute(
                    tasks.text(
                        "INSERT INTO tasks (id, kind, title, state, dedupe_key, created_at)"
                        " VALUES (:id, :kind, :title, :state, :key, datetime('now'))"
                    ),
                    {
                        "id": f"t{index}",
                        "kind": tasks.KIND_SCRAPE,
                        "title": "刮削",
                        "state": tasks.INTERRUPTED,
                        "key": "scrape:579:只有神知道的世界",
                    },
                )
            await session.commit()

            result = await tasks.recover_on_startup(session)
            self.assertEqual(result["requeued"], 1)
            self.assertEqual(result["superseded"], 2)

            rows = await tasks.list_tasks(session, states=(tasks.QUEUED,))
            self.assertEqual(len(rows), 1)

    async def test_import_not_requeued(self) -> None:
        async with self.factory() as session:
            task_id = await tasks.create(session, kind=tasks.KIND_IMPORT, title="导入")
            await tasks.start(session, task_id)
            await tasks.recover_on_startup(session)
            rows = await tasks.list_tasks(session)
            self.assertEqual(rows[0]["state"], tasks.INTERRUPTED)
