"""infra 漫画元数据渠道。"""

from __future__ import annotations

import unittest

from app.library.domain.models import ResourceType
from app.scrape.application.providers import providers_for
from app.scrape.application.providers.infra_comics import InfraComicProvider


class FakeHub:
    def __init__(self) -> None:
        self.closed = False
        self.search_args: tuple[str, list[str], int, int] | None = None
        self.detail_args: tuple[str, str, dict] | None = None

    async def aclose(self) -> None:
        self.closed = True

    async def search(self, keyword: str, platforms: list[str], page: int, page_size: int) -> dict:
        self.search_args = (keyword, platforms, page, page_size)
        return {
            "items": [
                {
                    "platform": "jmcomic",
                    "id": "1491031",
                    "title": "忍者之夜",
                    "cover": "https://cdn.example.test/1491031.jpg",
                },
                {"platform": "mangadex", "id": "ignored", "title": "不在白名单"},
                {"platform": "nhentai", "id": "", "title": "坏数据"},
            ],
            "errors": [],
        }

    async def detail(self, platform: str, comic_id: str, **extra: object) -> dict:
        self.detail_args = (platform, comic_id, dict(extra))
        return {
            "schema_version": "1.0",
            "kind": "comic",
            "item": {
                "platform": platform,
                "id": comic_id,
                "title": "忍者之夜",
                "creator": "Various",
                "description": "忍者的夜晚。",
                "cover": "https://cdn.example.test/1491031.jpg",
                "url": "https://18comic.vip/album/1491031/",
                "tags": ["中文", "同人"],
                "stats": {"pages": 23, "status": "ongoing"},
                "extra": {"category": {"id": "1", "title": "同人"}},
                "raw": {"title_jpn": "忍びの夜"},
            },
        }


class InfraComicProviderTest(unittest.IsolatedAsyncioTestCase):
    async def test_search_maps_platform_and_key(self) -> None:
        hub = FakeHub()
        provider = InfraComicProvider(lambda: hub)
        hits = await provider.search("忍者")
        self.assertEqual(
            hub.search_args, ("忍者", ["jmcomic", "ehentai", "nhentai"], 1, 10)
        )
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].title, "忍者之夜")
        self.assertEqual(hits[0].key, "infracomic:jmcomic:1491031")
        self.assertEqual(hits[0].source, "infracomic")
        self.assertEqual(hits[0].thumbnail_url, "https://cdn.example.test/1491031.jpg")
        self.assertTrue(hub.closed)

    async def test_search_reports_errors_when_empty(self) -> None:
        class FailingHub(FakeHub):
            async def search(self, keyword: str, platforms: list[str], page: int, page_size: int) -> dict:
                return {
                    "items": [],
                    "errors": [{"platform": "jmcomic", "message": "域名不可用"}],
                }

        provider = InfraComicProvider(FailingHub)
        with self.assertRaisesRegex(RuntimeError, "域名不可用"):
            await provider.search("忍者")

    async def test_detail_maps_catalog_and_aliases(self) -> None:
        hub = FakeHub()
        provider = InfraComicProvider(lambda: hub)
        detail = await provider.detail("infracomic:jmcomic:1491031")
        self.assertEqual(hub.detail_args, ("jmcomic", "1491031", {}))
        self.assertEqual(detail.title, "忍者之夜")
        self.assertEqual(detail.synopsis, "忍者的夜晚。")
        self.assertEqual(detail.tags, ["中文", "同人"])
        self.assertEqual(detail.poster_url, "https://cdn.example.test/1491031.jpg")
        self.assertEqual(detail.source_ref, "infracomic:jmcomic:1491031")
        self.assertIsNotNone(detail.catalog)
        assert detail.catalog is not None
        self.assertEqual(detail.catalog.source, "infracomic")
        self.assertEqual(detail.catalog.platform, "禁漫天堂")
        self.assertEqual(detail.catalog.aliases, ["忍びの夜"])
        self.assertIn({"key": "页数", "value": "23"}, detail.catalog.infobox)
        self.assertIn({"key": "分类", "value": "同人"}, detail.catalog.infobox)
        self.assertTrue(hub.closed)

    async def test_detail_forwards_ehentai_token(self) -> None:
        hub = FakeHub()
        provider = InfraComicProvider(lambda: hub)
        await provider.detail("infracomic:ehentai:1234567:abcdef0123")
        self.assertEqual(
            hub.detail_args, ("ehentai", "1234567", {"token": "abcdef0123"})
        )

    async def test_invalid_key(self) -> None:
        provider = InfraComicProvider(FakeHub)
        for key in ("infracomic", "infracomic:mangadex:1", "infracomic:jmcomic:"):
            with self.assertRaises(RuntimeError):
                await provider.detail(key)

    async def test_route_puts_mangadex_first_and_infra_second(self) -> None:
        names = [type(provider).__name__ for provider in providers_for(ResourceType.COMIC)]
        self.assertEqual(
            names[:2], ["MangaDexProvider", "InfraComicProvider"]
        )
        self.assertIn("BangumiProvider", names)
