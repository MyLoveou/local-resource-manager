"""JavBus 真实结构解析与可选的真实网络回归。"""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from app.library.domain.models import ResourceType
from app.scrape.application.images import _image_headers, allowed_poster
from app.scrape.application.providers import provider_for_key, providers_for
from app.scrape.application.providers.javbus import JavBusProvider, _fetch, parse_detail

FIXTURE = Path(__file__).parent / "fixtures" / "javbus_ssis001.html"


class JavBusParseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.html = FIXTURE.read_text(encoding="utf-8")

    def test_parses_real_page_structure(self) -> None:
        detail = parse_detail(self.html, "SSIS-001")
        self.assertEqual(detail.source_ref, "javbus:SSIS-001")
        self.assertEqual(detail.title, "一ヶ月間の禁欲生活")
        self.assertEqual(detail.catalog.date, "2021-02-18")
        self.assertEqual(detail.catalog.platform, "S1 NO.1 STYLE")
        self.assertEqual(detail.tags, ["巨乳", "痴女", "単体作品"])
        self.assertEqual(detail.poster_url, "https://www.javbus.com/pics/cover/83ie_b.jpg")
        self.assertIn("https://www.javbus.com/pics/cover/83ie_b.jpg", detail.cover_urls)

        infobox = {row["key"]: row["value"] for row in detail.catalog.infobox}
        self.assertEqual(infobox["AV号"], "SSIS-001")
        self.assertEqual(infobox["番号"], "SSIS-001")
        self.assertEqual(infobox["番剧名称"], "一ヶ月間の禁欲生活")
        self.assertEqual(infobox["演员"], "葵つかさ、乙白さやか")
        self.assertEqual(infobox["导演"], "監督 太郎")
        self.assertEqual(infobox["类别"], "巨乳、痴女、単体作品")

    def test_cover_host_uses_javbus_headers(self) -> None:
        url = "https://www.javbus.com/pics/cover/83ie_b.jpg"
        self.assertTrue(allowed_poster(url))
        headers = _image_headers(url)
        self.assertEqual(headers["Referer"], "https://www.javbus.com/")
        self.assertIn("age=verified", headers["Cookie"])


class JavBusProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_search_requires_a_code(self) -> None:
        provider = JavBusProvider()
        self.assertEqual(await provider.search("没有番号的标题"), [])
        hits = await provider.search("SSIS-001 一ヶ月間の禁欲生活")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].key, "javbus:SSIS-001")

    async def test_rejects_invalid_key(self) -> None:
        with self.assertRaises(RuntimeError):
            await JavBusProvider().detail("tmdb:1")

    def test_registered_for_av_route(self) -> None:
        self.assertIsInstance(provider_for_key("javbus:SSIS-001"), JavBusProvider)
        providers = providers_for(ResourceType.AV)
        self.assertIsInstance(providers[0], JavBusProvider)
        self.assertTrue(any(isinstance(item, JavBusProvider) for item in providers))


class _FakeResponse:
    def __init__(self, content: str, url: str = "https://www.javbus.com/SSIS-001") -> None:
        self.content = content.encode("utf-8")
        self.url = url

    def raise_for_status(self) -> None:
        return None


class _FakeClient:
    def __init__(self, response: _FakeResponse) -> None:
        self._response = response

    async def __aenter__(self) -> "_FakeClient":
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def get(self, _url: str) -> _FakeResponse:
        return self._response


class JavBusFetchTests(unittest.IsolatedAsyncioTestCase):
    async def test_rejects_age_verification_page(self) -> None:
        page = "<html><title>Age Verification JavBus</title><body>confirm</body></html>"
        with patch(
            "app.scrape.application.providers.javbus.httpx.AsyncClient",
            return_value=_FakeClient(_FakeResponse(page)),
        ):
            with self.assertRaisesRegex(RuntimeError, "年龄验证"):
                await _fetch("SSIS-001")

    async def test_returns_utf8_detail_page(self) -> None:
        page = "<html><title>SSIS-001</title><body>ok</body></html>"
        with patch(
            "app.scrape.application.providers.javbus.httpx.AsyncClient",
            return_value=_FakeClient(_FakeResponse(page)),
        ):
            self.assertIn("SSIS-001", await _fetch("SSIS-001"))


class JavBusLiveTests(unittest.IsolatedAsyncioTestCase):
    @unittest.skipUnless(
        os.environ.get("SM_AV_LIVE_TEST") == "1",
        "set SM_AV_LIVE_TEST=1 to run the real JavBus request",
    )
    async def test_live_ssis001(self) -> None:
        try:
            detail = await JavBusProvider().detail("javbus:SSIS-001")
        except (httpx.HTTPError, RuntimeError) as exc:
            self.skipTest(f"JavBus unreachable from this network: {exc}")
        self.assertEqual(detail.catalog.source_id, "SSIS-001")
        self.assertEqual(detail.catalog.date, "2021-02-18")
        self.assertTrue(detail.poster_url and detail.poster_url.startswith("https://"))
        self.assertTrue(detail.tags)
