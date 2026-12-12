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
