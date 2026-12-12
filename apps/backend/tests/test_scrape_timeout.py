"""F6 回归：外部 HTTP 有默认上限，超时不会把写门占住。

三件事各一组用例：
1. 默认值来自 http_defaults.http_timeout()，环境变量可覆盖、非法值回落；
2. provider 层面挂起的 transport 会抛 httpx.TimeoutException（不无限等）；
3. 作业层面超时被映射成失败，且网络阶段不持 background_write 写门（迁移/备份能拿到门）。
"""

import asyncio
import httpx
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from app.scrape.application import queue as scrape_queue
from app.scrape.application.http_defaults import http_timeout
from app.shared import maintenance


class HttpTimeoutDefaultsTests(unittest.TestCase):
    def test_defaults_cap_connect_and_total(self) -> None:
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SCRAPE_HTTP_TIMEOUT", None)
            os.environ.pop("SCRAPE_CONNECT_TIMEOUT", None)
            timeout = http_timeout()
        self.assertEqual(timeout.connect, 10.0)
        self.assertEqual(timeout.read, 60.0)

    def test_env_overrides(self) -> None:
        with patch.dict(
            os.environ, {"SCRAPE_HTTP_TIMEOUT": "7", "SCRAPE_CONNECT_TIMEOUT": "3"}
        ):
            timeout = http_timeout()
        self.assertEqual(timeout.connect, 3.0)
        self.assertEqual(timeout.read, 7.0)

    def test_invalid_env_falls_back(self) -> None:
        with patch.dict(
            os.environ, {"SCRAPE_HTTP_TIMEOUT": "abc", "SCRAPE_CONNECT_TIMEOUT": "0"}
        ):
            timeout = http_timeout()
        self.assertEqual(timeout.connect, 10.0)
        self.assertEqual(timeout.read, 60.0)


class ProviderTimeoutTests(unittest.IsolatedAsyncioTestCase):
    async def test_transport_timeout_propagates(self) -> None:
        async def timeout(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("timed out", request=request)

        client = httpx.AsyncClient(transport=httpx.MockTransport(timeout))
        from app.scrape.application.providers.tmdb import TmdbProvider

        provider = TmdbProvider(client=client)
        try:
            with patch(
                "app.scrape.application.providers.tmdb.tmdb_api_key",
                return_value="key",
            ):
                with self.assertRaises(httpx.TimeoutException):
                    await provider.search("query")
        finally:
            await client.aclose()

    async def test_own_client_uses_default_timeout(self) -> None:
        captured: dict = {}
        closed: list[bool] = []

        class FakeClient:
            def __init__(self, *args, **kwargs) -> None:
                captured.update(kwargs)

            async def get(self, *args, **kwargs) -> httpx.Response:
                raise AssertionError("网络被打断，不应走到解析")

            async def aclose(self) -> None:
                closed.append(True)

        from app.scrape.application.providers.tmdb import TmdbProvider

        with (
            patch(
                "app.scrape.application.providers.tmdb.httpx.AsyncClient", FakeClient
            ),
            patch(
                "app.scrape.application.providers.tmdb.tmdb_api_key",
                return_value="key",
            ),
        ):
            with self.assertRaises(AssertionError):
                await TmdbProvider().search("query")

        timeout = captured["timeout"]
        self.assertEqual(timeout.connect, 10.0)
        self.assertEqual(timeout.read, 60.0)
        self.assertEqual(closed, [True])


class QueueTimeoutTests(unittest.IsolatedAsyncioTestCase):
    async def test_timeout_marks_failed_and_releases_write_gate(self) -> None:
        run_gate = asyncio.Queue()
        session = MagicMock()
        session.rollback = AsyncMock()
        sessions = MagicMock()
        sessions.return_value.__aenter__.return_value = session
        job = SimpleNamespace(id=9, is_terminal=False)

        async def hang(_target) -> list:
            # 网络阶段若仍持写门，迁移永远拿不到门；这里直接断言门是空的
            if maintenance.reserve_relocation():
                maintenance.finish_relocation()
                await run_gate.put(True)
            else:
                await run_gate.put(False)
            await asyncio.sleep(5)
            return []

        with (
            patch.object(scrape_queue, '_queue', asyncio.Queue()),
            patch.object(scrape_queue, 'JOB_TIMEOUT_SEC', 0.1),
            patch.object(scrape_queue, 'get_session_factory', return_value=sessions),
            patch.object(
                scrape_queue.ScrapeRepository, 'get_job', AsyncMock(return_value=job)
            ),
            patch.object(scrape_queue, 'claim_task', AsyncMock(return_value='task-1')),
            patch.object(
                scrape_queue,
                'prepare_search',
                AsyncMock(return_value=SimpleNamespace(resource=object(), query=None)),
            ),
            patch.object(scrape_queue, 'search_hits', side_effect=hang),
            patch.object(scrape_queue, 'fail_search', AsyncMock()) as fail_search,
            patch.object(scrape_queue.tasks, 'fail', AsyncMock()) as fail,
            patch.object(scrape_queue.tasks, 'finish', AsyncMock()) as finish,
        ):
            worker = asyncio.create_task(scrape_queue._worker_loop())
            try:
                await scrape_queue.enqueue_job(job.id)
                await asyncio.wait_for(scrape_queue.scrape_queue().join(), timeout=5)
                self.assertTrue(await asyncio.wait_for(run_gate.get(), timeout=1))
                fail_search.assert_awaited_once_with(session, job.id, '搜索超时')
                fail.assert_awaited_once_with(session, 'task-1', '搜索超时')
                finish.assert_not_awaited()
            finally:
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)

        self.assertFalse(maintenance.relocation_in_progress())
        self.assertTrue(maintenance.reserve_relocation())
        maintenance.finish_relocation()


if __name__ == '__main__':
    unittest.main()
