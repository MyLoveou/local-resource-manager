"""Exercise the queue worker through real enqueue and completion signals."""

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
        with (
            patch.object(scrape_queue, '_queue', queue),
            patch.object(scrape_queue, 'get_session_factory', return_value=sessions),
            patch.object(scrape_queue.ScrapeRepository, 'get_job', AsyncMock(return_value=job)),
            patch.object(scrape_queue, 'claim_task', AsyncMock(side_effect=['original', 'retry'])) as claim,
            patch.object(scrape_queue, 'run_search', AsyncMock(side_effect=[
                SimpleNamespace(status=ScrapeJobStatus.DONE), RuntimeError('offline'),
            ])),
            patch.object(scrape_queue.tasks, 'finish', AsyncMock()) as finish,
            patch.object(scrape_queue.tasks, 'fail', AsyncMock()) as fail,
            patch.object(scrape_queue, '_mark_failed', AsyncMock()) as mark_failed,
        ):
            worker = asyncio.create_task(scrape_queue._worker_loop())
            try:
                for _ in range(2):
                    await scrape_queue.enqueue_job(job.id)
                    await asyncio.wait_for(queue.join(), timeout=3)
                self.assertEqual(claim.await_count, 2)
                finish.assert_awaited_once_with(session, 'original')
                mark_failed.assert_awaited_once_with(job.id, 'offline')
                fail.assert_awaited_once_with(session, 'retry', 'offline')
            finally:
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)

    def test_timeout_is_bounded(self) -> None:
        self.assertGreaterEqual(scrape_queue.JOB_TIMEOUT_SEC, 0)
        self.assertLessEqual(scrape_queue.JOB_TIMEOUT_SEC, 300)
