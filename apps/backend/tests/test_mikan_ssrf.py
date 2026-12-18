"""M-3：蜜柑基址可被设置导入/环境变量覆盖，发请求前必须过 SSRF 校验。"""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

import httpx

from app.scrape.application.providers.mikan import MikanProvider
from app.shared.errors import DownloadError

PUBLIC_BASE = "https://93.184.216.34"


class MikanBaseUrlTests(unittest.IsolatedAsyncioTestCase):
    async def test_private_http_base_is_rejected_before_request(self) -> None:
        requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return httpx.Response(200, text="<html></html>")

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        provider = MikanProvider(client=client)
        try:
            with patch.dict(os.environ, {"MIKAN_BASE_URL": "http://127.0.0.1:8999"}, clear=False):
                with self.assertRaises(DownloadError) as ctx:
                    await provider.search("demo")
                self.assertIn("蜜柑地址不可用", str(ctx.exception))
                with self.assertRaises(DownloadError):
                    await provider.detail("mikan:1")
            self.assertEqual(requests, [])
        finally:
            await client.aclose()

    async def test_non_global_literal_base_is_rejected(self) -> None:
        requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return httpx.Response(200, text="<html></html>")

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        provider = MikanProvider(client=client)
        try:
            with patch.dict(os.environ, {"MIKAN_BASE_URL": "http://100.64.0.1"}, clear=False):
                with self.assertRaises(DownloadError):
                    await provider.search("demo")
            self.assertEqual(requests, [])
        finally:
            await client.aclose()

    async def test_redirect_to_private_address_is_rejected(self) -> None:
        requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return httpx.Response(
                302, headers={"location": "http://127.0.0.1:9/secret"}
            )

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        provider = MikanProvider(client=client)
        try:
            with patch(
                "app.scrape.application.providers.mikan.mikan_base_url",
                return_value=PUBLIC_BASE,
            ):
                with self.assertRaises(DownloadError) as ctx:
                    await provider.search("demo")
            self.assertIn("重定向不可用", str(ctx.exception))
            self.assertEqual(len(requests), 1)
        finally:
            await client.aclose()

    async def test_public_base_still_works(self) -> None:
        requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return httpx.Response(
                200,
                text='<a href="/Home/Bangumi/77"><span class="an-text" title="作品"></span></a>',
            )

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        provider = MikanProvider(client=client)
        try:
            with patch(
                "app.scrape.application.providers.mikan.mikan_base_url",
                return_value=PUBLIC_BASE + "/",
            ):
                hits = await provider.search("作品")
            self.assertEqual([hit.key for hit in hits], ["mikan:77"])
            self.assertEqual(hits[0].title, "作品")
            self.assertEqual(len(requests), 1)
            self.assertEqual(requests[0].url.path, "/Home/Search")
            self.assertEqual(requests[0].url.params["searchstr"], "作品")
        finally:
            await client.aclose()


if __name__ == "__main__":
    unittest.main()
