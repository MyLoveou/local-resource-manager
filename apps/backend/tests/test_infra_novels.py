"""infra 中文网文元数据渠道。"""

from __future__ import annotations

import asyncio

import unittest

from app.library.domain.models import ResourceType
from app.scrape.application.providers import providers_for
from app.scrape.application.providers.infra_novels import InfraNovelProvider


class FakeAdapter:
    def __init__(self) -> None:
        self.closed = False

    async def aclose(self) -> None:
        self.closed = True


class FakeHub:
    def __init__(self) -> None:
        self.search_args: tuple[str, list[str], int, int] | None = None
        self.book_args: tuple[str, str] | None = None

    async def search(self, keyword: str, platforms: list[str], page: int, page_size: int) -> dict:
        self.search_args = (keyword, platforms, page, page_size)
        return {
            "items": [
                {
                    "platform": "fanqie",
                    "book_id": "7143038691944959011",
                    "book_name": "我被系统托管了",
                    "author": "红月",
                    "cover": "https://example.com/cover.jpg",
                    "word_count": 123456,
                },
                {"platform": "qidian", "book_id": "", "book_name": "坏数据"},
            ],
            "errors": [],
        }

    async def book(self, platform: str, book_id: str) -> dict:
        self.book_args = (platform, book_id)
        return {
            "platform": platform,
            "book_id": book_id,
            "book_name": "我被系统托管了",
            "author": "红月",
            "intro": "系统误把主角当成了管理员。",
            "cover": "https://example.com/cover.jpg",
            "word_count": 123456,
            "status": "连载中",
            "category": "玄幻",
            "tags": ["系统流", "轻松"],
        }


class InfraNovelProviderTest(unittest.IsolatedAsyncioTestCase):
    async def test_search_maps_platform_and_key(self) -> None:
        hub = FakeHub()
        adapters = [FakeAdapter()]
        provider = InfraNovelProvider(lambda: (hub, adapters))
        hits = await provider.search("系统")
        self.assertEqual(hub.search_args, ("系统", ["fanqie", "qidian", "ciweimao"], 1, 10))
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].title, "我被系统托管了")
        self.assertEqual(hits[0].key, "infra:fanqie:7143038691944959011")
        self.assertEqual(hits[0].source, "infra")
        self.assertTrue(adapters[0].closed)

    async def test_detail_maps_catalog(self) -> None:
        hub = FakeHub()
        adapters = [FakeAdapter()]
        provider = InfraNovelProvider(lambda: (hub, adapters))
        detail = await provider.detail("infra:qidian:1035755578")
        self.assertEqual(hub.book_args, ("qidian", "1035755578"))
        self.assertEqual(detail.title, "我被系统托管了")
        self.assertEqual(detail.synopsis, "系统误把主角当成了管理员。")
        self.assertEqual(detail.tags, ["系统流", "轻松", "玄幻"])
        self.assertEqual(detail.source_ref, "infra:qidian:1035755578")
        self.assertIsNotNone(detail.catalog)
        assert detail.catalog is not None
        self.assertEqual(detail.catalog.source, "infra")
        self.assertEqual(detail.catalog.platform, "起点中文网")
        self.assertIn({"key": "字数", "value": "123,456"}, detail.catalog.infobox)
        self.assertTrue(adapters[0].closed)

    async def test_invalid_key(self) -> None:
        provider = InfraNovelProvider(lambda: (FakeHub(), []))
        with self.assertRaises(RuntimeError):
            await provider.detail("infra:nope:1")

    async def test_route_prefers_infra(self) -> None:
        names = [type(provider).__name__ for provider in providers_for(ResourceType.NOVEL)]
        self.assertEqual(names[0], "InfraNovelProvider")
        self.assertIn("GoogleBooksProvider", names)
        self.assertIn("OpenLibraryProvider", names)


class _EnrichHub:
    async def book(self, platform: str, book_id: str) -> dict:
        return {"book_id": book_id, "book_name": "缺字段", "author": "作者"}

    async def search(self, query: str, **kwargs) -> dict:
        return {
            "items": [
                {
                    "book_id": "1",
                    "book_name": "缺字段",
                    "intro": "补全简介",
                    "cover": "https://example.test/cover.jpg",
                    "category": "分类",
                }
            ]
        }


def test_detail_enriches_missing_fields_from_search():
    provider = InfraNovelProvider(hub_factory=lambda: (_EnrichHub(), []))
    detail = asyncio.run(provider.detail("infra:qidian:1"))
    assert detail.synopsis == "补全简介"
    assert detail.poster_url == "https://example.test/cover.jpg"
    assert detail.tags == ["分类"]
