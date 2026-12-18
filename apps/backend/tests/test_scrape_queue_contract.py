"""Exercise the queue worker through real enqueue and completion signals.

三段式改造（短写 → 纯网络 → 短写）后，断言的契约不变：
成功的作业收尾 task 为 finished；失败的作业把 job 落 failed 并把 task 标失败，
且队列继续跑下一个任务（不会卡死）。
"""

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from app.scrape.application import queue as scrape_queue
from app.scrape.domain.models import ScrapeJobStatus


class QueueContractTests(unittest.IsolatedAsyncioTestCase):
    async def test_worker_finishes_or_fails_the_claimed_task(self) -> None:
        queue = asyncio.Queue()
        session = MagicMock()
        sessions = MagicMock()
        sessions.return_value.__aenter__.return_value = session
        job = SimpleNamespace(id=7, is_terminal=False)
        target = SimpleNamespace(resource=object(), query=None)
        done = SimpleNamespace(status=ScrapeJobStatus.DONE, error=None)
        with (
            patch.object(scrape_queue, '_queue', queue),
            patch.object(scrape_queue, 'get_session_factory', return_value=sessions),
            patch.object(scrape_queue.ScrapeRepository, 'get_job', AsyncMock(return_value=job)),
            patch.object(scrape_queue, 'claim_task', AsyncMock(side_effect=['original', 'retry'])) as claim,
            patch.object(scrape_queue, 'prepare_search', AsyncMock(return_value=target)),
            patch.object(scrape_queue, 'search_hits', AsyncMock(side_effect=[
                [], RuntimeError('offline'),
            ])),
            patch.object(scrape_queue, 'finish_search', AsyncMock(return_value=done)),
            patch.object(scrape_queue, 'fail_search', AsyncMock()) as fail_search,
            patch.object(scrape_queue.tasks, 'finish', AsyncMock()) as finish,
            patch.object(scrape_queue.tasks, 'fail', AsyncMock()) as fail,
        ):
            worker = asyncio.create_task(scrape_queue._worker_loop())
            try:
                for _ in range(2):
                    await scrape_queue.enqueue_job(job.id)
                    await asyncio.wait_for(queue.join(), timeout=3)
                self.assertEqual(claim.await_count, 2)
                finish.assert_awaited_once_with(session, 'original')
                fail_search.assert_awaited_once_with(session, job.id, 'offline')
                fail.assert_awaited_once_with(session, 'retry', 'offline')
            finally:
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)

    def test_timeout_is_bounded(self) -> None:
        self.assertGreater(scrape_queue.JOB_TIMEOUT_SEC, 0)
        self.assertLessEqual(scrape_queue.JOB_TIMEOUT_SEC, 300)
        self.assertEqual(
            scrape_queue.DEFAULT_JOB_TIMEOUT_SEC, scrape_queue.JOB_TIMEOUT_SEC
        )


class WorkerStartRecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_worker_start_recovers_jobs_queued_before_worker_existed(self) -> None:
        """M6：worker 启动前落库的 queued job 由启动补偿扫描捞回，不依赖直接入队。"""
        order: list[str] = []
        queue: asyncio.Queue[int] = asyncio.Queue()

        async def recover() -> None:
            order.append("recover")
            queue.put_nowait(11)

        async def worker_loop() -> None:
            order.append("loop")

        with (
            patch.object(scrape_queue, "_queue", queue),
            patch.object(scrape_queue, "_worker", None),
            patch.object(scrape_queue, "recover_unfinished", recover),
            patch.object(scrape_queue, "_worker_loop", worker_loop),
        ):
            scrape_queue.start_scrape_worker()
            for _ in range(50):
                if order == ["recover", "loop"]:
                    break
                await asyncio.sleep(0.01)
            self.assertEqual(order, ["recover", "loop"])
            self.assertEqual(queue.get_nowait(), 11)
            await scrape_queue.stop_scrape_worker()

    async def test_terminal_job_does_not_pay_throttle_sleep(self) -> None:
        """重复入队/已终态的旧 id 不应再各睡 0.25s（恢复入队翻倍的性能回归）。"""
        queue: asyncio.Queue[int] = asyncio.Queue()
        sessions = MagicMock()
        with (
            patch.object(scrape_queue, "_queue", queue),
            patch.object(scrape_queue, "get_session_factory", return_value=sessions),
            patch.object(scrape_queue, "_run_job", AsyncMock(return_value=False)),
            patch.object(scrape_queue.asyncio, "sleep", AsyncMock()) as sleep,
        ):
            worker = asyncio.create_task(scrape_queue._worker_loop())
            try:
                queue.put_nowait(7)
                await asyncio.wait_for(queue.join(), timeout=2)
                self.assertEqual(sleep.await_count, 0)
            finally:
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)

    def test_main_does_not_recover_before_worker(self) -> None:
        """启动补偿只能由 _worker_main 做一次：main.py 不要再直接 recover_unfinished。"""
        from pathlib import Path

        source = (
            Path(__file__).resolve().parents[1] / "app" / "main.py"
        ).read_text(encoding="utf-8")
        self.assertNotIn("await recover_unfinished()", source)
        self.assertNotIn("recover_unfinished, start_scrape_worker", source)
