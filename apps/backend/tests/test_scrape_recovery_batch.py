"""启动补偿的游标分批回归：内存有界、不漏不重、按序。

- 450 个 unfinished id：按 _RECOVERY_BATCH_SIZE 分批查询；每批 join 完才查下一批，
  队列峰值 <= 一批，所有 id 按升序恰好入队/消费一次。
- 快照之后 API 新建的 job 不归恢复扫描管（不会被重复入队），但 join 会等它一起跑完。
- 小批次边界（恰好整批 / 余数 / 空表 / 只有终态）。
- repo 的 list_unfinished_ids 用真实 SQLite 验证 WHERE/ORDER/LIMIT/快照上界/游标稳定。
"""

from __future__ import annotations

import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.scrape.application import queue as scrape_queue
from app.scrape.domain.models import ScrapeJobStatus
from app.scrape.infrastructure.orm import ScrapeJobRow
from app.scrape.infrastructure.repo import ScrapeRepository
from app.shared.db.migrations import migrate


class _RecordingQueue(asyncio.Queue[int]):
    """记录 put 顺序与 qsize 峰值，断言恢复不会在内存里堆下全部 id。"""

    def __init__(self) -> None:
        super().__init__()
        self.puts: list[int] = []
        self.peak = 0

    def put_nowait(self, item: int) -> None:
        super().put_nowait(item)
        self.puts.append(item)
        self.peak = max(self.peak, self.qsize())


async def _drive_recovery(
    unfinished: list[int],
    *,
    batch: int | None = None,
    max_id: int | None = None,
    on_job=None,
):
    """用真实的 _worker_loop + recover_unfinished 跑一遍，repo 换成内存假实现。

    on_job(job_id, rows) 可在消费过程中模拟 API 新入队（向 rows 追加新 job 并
    enqueue_job）。返回查询记录、消费顺序、队列记录等，供各用例断言。
    """
    rows = list(unfinished)
    snapshot_max = max_id if max_id is not None else (max(rows) if rows else 0)
    queue = _RecordingQueue()
    queries: list[tuple[int, int, int | None]] = []
    drained_at_query: list[tuple[int, int]] = []
    seen_queries: list[tuple[int, int]] = []
    consumed: list[int] = []

    class FakeRepo:
        def __init__(self, session) -> None:
            self._session = session

        async def max_job_id(self) -> int:
            return snapshot_max

        async def list_unfinished_ids(
            self, after_id: int = 0, limit: int = 200, max_id: int | None = None
        ) -> list[int]:
            queries.append((after_id, limit, max_id))
            drained_at_query.append((queue.qsize(), queue._unfinished_tasks))
            candidates = [i for i in rows if i > after_id and (max_id is None or i <= max_id)]
            return candidates[:limit]

    async def fake_run_job(session, job_id: int) -> bool:
        # 记下该 job 开始处理时已经发生了多少次分页查询。
        seen_queries.append((job_id, len(queries)))
        consumed.append(job_id)
        if on_job is not None:
            await on_job(job_id, rows)
        return False

    sessions = MagicMock()
    sessions.return_value.__aenter__.return_value = MagicMock()
    effective_batch = scrape_queue._RECOVERY_BATCH_SIZE if batch is None else batch
    with (
        patch.object(scrape_queue, "_queue", queue),
        patch.object(scrape_queue, "get_session_factory", return_value=sessions),
        patch.object(scrape_queue, "ScrapeRepository", FakeRepo),
        patch.object(scrape_queue, "_run_job", fake_run_job),
        patch.object(scrape_queue, "_RECOVERY_BATCH_SIZE", effective_batch),
    ):
        worker = asyncio.create_task(scrape_queue._worker_loop())
        try:
            await asyncio.wait_for(scrape_queue.recover_unfinished(), timeout=10)
        finally:
            worker.cancel()
            await asyncio.gather(worker, return_exceptions=True)
    return {
        "queue": queue,
        "queries": queries,
        "drained": drained_at_query,
        "seen": seen_queries,
        "consumed": consumed,
        "batch": effective_batch,
    }


class RecoveryBatchTests(unittest.IsolatedAsyncioTestCase):
    async def test_450_ids_recovered_in_cursor_batches_once_in_order(self) -> None:
        ids = list(range(1, 451))
        result = await _drive_recovery(ids)
        batch = result["batch"]
        self.assertLess(batch, len(ids))  # 走多批
        self.assertEqual(result["queries"], [(a, batch, 450) for a in range(0, 451, batch)])
        self.assertEqual(result["consumed"], ids)
        self.assertEqual(result["queue"].puts, ids)
        self.assertEqual(len(set(result["consumed"])), len(ids))
        self.assertEqual(result["queue"].peak, batch)

        # 每批只在整批消费完后才查下一批：处理第 k 批的 job 时只发生过 k 次查询。
        self.assertEqual(
            result["seen"], [(job_id, (job_id - 1) // batch + 1) for job_id in ids]
        )
        self.assertEqual(result["drained"][0], (0, 0))
        self.assertTrue(all(d == (0, 0) for d in result["drained"][1:]))

    async def test_new_job_enqueued_by_api_during_recovery_is_not_scanned_or_duplicated(self) -> None:
        batch = scrape_queue._RECOVERY_BATCH_SIZE
        self.assertLess(batch, 250)
        new_id = 251

        async def api_enqueues_new_job(job_id: int, rows: list[int]) -> None:
            if job_id == 1:
                # 快照之后 API 新建一条 queued job 并自己入队（id > 快照上界）。
                rows.append(new_id)
                await scrape_queue.enqueue_job(new_id)

        result = await _drive_recovery(
            list(range(1, 251)), on_job=api_enqueues_new_job
        )
        # 快照上界固定为 250：新 job 251 不在恢复的查询结果里，只由 API 入队一次。
        self.assertTrue(all(q[2] == 250 for q in result["queries"]))
        self.assertEqual(
            [q[0] for q in result["queries"]], list(range(0, 251, batch))
        )
        expected = (
            list(range(1, batch + 1))
            + [new_id]
            + list(range(batch + 1, 251))
        )
        self.assertEqual(result["consumed"], expected)
        self.assertEqual(result["queue"].puts, expected)
        self.assertEqual(result["queue"].puts.count(new_id), 1)
        for job_id in range(1, 251):
            self.assertEqual(result["consumed"].count(job_id), 1)
        self.assertLessEqual(result["queue"].peak, batch)
        # 251 在第一批 join 期间就被消费，说明 join 确实等了 API 新任务。
        self.assertIn((new_id, 1), result["seen"])
        self.assertIn((batch + 1, 2), result["seen"])

    async def test_small_batch_boundaries_with_id_gaps(self) -> None:
        # 2 条整批 / 2 条整批 / 1 条余数（id 有缺口，模拟中间有终态行）。
        ids = [1, 2, 3, 4, 6]
        result = await _drive_recovery(ids, batch=2)
        self.assertEqual(
            result["queries"],
            [(0, 2, 6), (2, 2, 6), (4, 2, 6)],
        )
        self.assertEqual(result["consumed"], ids)
        self.assertEqual(result["queue"].puts, ids)
        self.assertEqual(result["queue"].peak, 2)

    async def test_exact_multiple_stops_without_extra_query(self) -> None:
        result = await _drive_recovery([1, 2, 3, 4], batch=2)
        self.assertEqual(result["queries"], [(0, 2, 4), (2, 2, 4)])
        self.assertEqual(result["consumed"], [1, 2, 3, 4])
        self.assertEqual(result["queue"].peak, 2)

    async def test_empty_table_does_nothing(self) -> None:
        result = await _drive_recovery([])
        self.assertEqual(result["queries"], [])
        self.assertEqual(result["queue"].puts, [])
        self.assertEqual(result["consumed"], [])
        self.assertEqual(result["queue"].peak, 0)

    async def test_table_with_only_terminal_jobs_queries_once_and_enqueues_nothing(self) -> None:
        result = await _drive_recovery([], max_id=5)
        self.assertEqual(result["queries"], [(0, scrape_queue._RECOVERY_BATCH_SIZE, 5)])
        self.assertEqual(result["queue"].puts, [])
        self.assertEqual(result["consumed"], [])
        self.assertEqual(result["queue"].peak, 0)

    async def test_worker_main_consumes_while_recovery_waits_on_join(self) -> None:
        """_worker_main 必须先起 _worker_loop 再补偿，否则 join 无人 task_done 会死锁。"""
        queue: asyncio.Queue[int] = asyncio.Queue()
        order: list[str] = []
        stop = asyncio.Event()

        async def recover() -> None:
            queue.put_nowait(1)
            await asyncio.wait_for(queue.join(), timeout=2)
            order.append("recovered")

        async def loop() -> None:
            job_id = await queue.get()
            try:
                order.append(f"consumed:{job_id}")
            finally:
                queue.task_done()
            await stop.wait()

        with (
            patch.object(scrape_queue, "_queue", queue),
            patch.object(scrape_queue, "recover_unfinished", recover),
            patch.object(scrape_queue, "_worker_loop", loop),
        ):
            task = asyncio.create_task(scrape_queue._worker_main())
            try:
                for _ in range(200):
                    if "recovered" in order:
                        break
                    await asyncio.sleep(0.01)
                self.assertEqual(order[:2], ["consumed:1", "recovered"])
            finally:
                stop.set()
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def test_cancelling_worker_main_while_recovery_waits_cancels_consumer(self) -> None:
        """stop_scrape_worker 在补偿等 join 时取消，也不能把 _worker_loop 子任务漏在后台。"""
        queue: asyncio.Queue[int] = asyncio.Queue()
        started = asyncio.Event()
        loop_closed = asyncio.Event()

        async def recover() -> None:
            queue.put_nowait(1)
            await queue.join()

        async def loop() -> None:
            await queue.get()
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                loop_closed.set()
                queue.task_done()

        with (
            patch.object(scrape_queue, "_queue", queue),
            patch.object(scrape_queue, "recover_unfinished", recover),
            patch.object(scrape_queue, "_worker_loop", loop),
        ):
            task = asyncio.create_task(scrape_queue._worker_main())
            await asyncio.wait_for(started.wait(), timeout=1)
            self.assertFalse(task.done())
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertTrue(loop_closed.is_set())


class RepoUnfinishedPaginationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "scrape.db"
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.factory() as session:
            resource = await ResourceRepository(session).create(
                Resource(type=ResourceType.VIDEO, title="clip.mp4", status=ResourceStatus.ACTIVE)
            )
            statuses = [
                ScrapeJobStatus.QUEUED,
                ScrapeJobStatus.RUNNING,
                ScrapeJobStatus.DONE,
                ScrapeJobStatus.QUEUED,
                ScrapeJobStatus.FAILED,
                ScrapeJobStatus.RUNNING,
                ScrapeJobStatus.QUEUED,
            ]
            for status in statuses:
                session.add(ScrapeJobRow(resource_id=resource.id, status=status.value))
            await session.commit()

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def test_cursor_filter_order_limit_and_snapshot_bound(self) -> None:
        async with self.factory() as session:
            repo = ScrapeRepository(session)
            self.assertEqual(await repo.max_job_id(), 7)
            self.assertEqual(await repo.list_unfinished_ids(), [1, 2, 4, 6, 7])
            self.assertEqual(await repo.list_unfinished_ids(after_id=0, limit=2), [1, 2])
            self.assertEqual(await repo.list_unfinished_ids(after_id=2, limit=2), [4, 6])
            self.assertEqual(await repo.list_unfinished_ids(after_id=6, limit=2), [7])
            self.assertEqual(await repo.list_unfinished_ids(after_id=7, limit=2), [])
            self.assertEqual(await repo.list_unfinished_ids(max_id=4), [1, 2, 4])
            self.assertEqual(await repo.list_unfinished_ids(after_id=2, max_id=4), [4])
            self.assertEqual(await repo.list_unfinished_ids(after_id=4, max_id=4), [])

    async def test_cursor_is_stable_when_earlier_rows_change_status_mid_paging(self) -> None:
        async with self.factory() as session:
            repo = ScrapeRepository(session)
            page1 = await repo.list_unfinished_ids(after_id=0, limit=2)
            self.assertEqual(page1, [1, 2])
            row = await session.get(ScrapeJobRow, 2)
            row.status = ScrapeJobStatus.DONE.value
            await session.commit()
            # 前面的行变终态后，按 id 游标继续不会像 OFFSET 分页那样跳过后面的行。
            page2 = await repo.list_unfinished_ids(after_id=page1[-1], limit=2)
            self.assertEqual(page2, [4, 6])
            page3 = await repo.list_unfinished_ids(after_id=page2[-1], limit=2)
            self.assertEqual(page3, [7])


if __name__ == "__main__":
    unittest.main()
