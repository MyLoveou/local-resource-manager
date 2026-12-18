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


class TitleFallbackHub(FakeHub):
    def __init__(self, title: str, raw: dict) -> None:
        super().__init__()
        self._title = title
        self._raw = raw

    async def detail(self, platform: str, comic_id: str, **extra: object) -> dict:
        payload = await super().detail(platform, comic_id, **extra)
        payload["item"]["title"] = self._title
        payload["item"]["raw"] = dict(self._raw)
        return payload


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

    async def test_open_failure_is_wrapped_for_search_and_detail(self) -> None:
        def failing_factory() -> object:
            raise ImportError("缺少 infra 依赖")

        provider = InfraComicProvider(failing_factory)
        with self.assertRaisesRegex(RuntimeError, "infra 漫画搜索失败：缺少 infra 依赖"):
            await provider.search("忍者")
        with self.assertRaisesRegex(RuntimeError, "infra 漫画详情失败：缺少 infra 依赖"):
            await provider.detail("infracomic:jmcomic:1491031")

    async def test_search_rejects_non_dict_payload(self) -> None:
        class ListPayloadHub(FakeHub):
            async def search(self, keyword: str, platforms: list[str], page: int, page_size: int) -> list:
                return []

        hub = ListPayloadHub()
        provider = InfraComicProvider(lambda: hub)
        with self.assertRaisesRegex(
            RuntimeError, "infra 漫画搜索返回格式异常：期望对象，实际为 list"
        ):
            await provider.search("忍者")
        self.assertTrue(hub.closed)

    async def test_detail_rejects_non_dict_payload(self) -> None:
        class ListPayloadHub(FakeHub):
            async def detail(self, platform: str, comic_id: str, **extra: object) -> list:
                return []

        hub = ListPayloadHub()
        provider = InfraComicProvider(lambda: hub)
        with self.assertRaisesRegex(
            RuntimeError, "infra 漫画详情返回格式异常：期望对象，实际为 list"
        ):
            await provider.detail("infracomic:jmcomic:1491031")
        self.assertTrue(hub.closed)

    async def test_search_truncates_keyword_to_200_after_strip(self) -> None:
        hub = FakeHub()
        provider = InfraComicProvider(lambda: hub)
        await provider.search("  " + "忍" * 250 + "  ")
        assert hub.search_args is not None
        self.assertEqual(hub.search_args[0], "忍" * 200)
        self.assertEqual(len(hub.search_args[0]), 200)

    async def test_detail_title_falls_back_to_raw_title_jpn_then_title(self) -> None:
        cases = (
            ({"title_jpn": "日本語タイトル", "title": "English title"}, "日本語タイトル"),
            ({"title_jpn": "   ", "title": "raw title"}, "raw title"),
        )
        for raw, expected in cases:
            with self.subTest(expected=expected):
                provider = InfraComicProvider(lambda raw=raw: TitleFallbackHub("  ", raw))
                detail = await provider.detail("infracomic:nhentai:1234567")
                self.assertEqual(detail.title, expected)

    async def test_detail_without_any_title_still_errors(self) -> None:
        provider = InfraComicProvider(
            lambda: TitleFallbackHub("  ", {"title_jpn": "", "title": "   "})
        )
        with self.assertRaisesRegex(RuntimeError, "infra 漫画条目缺少标题"):
            await provider.detail("infracomic:nhentai:1234567")

    async def test_ehentai_without_token_is_skipped(self) -> None:
        class MixedSearchHub(FakeHub):
            async def search(self, keyword: str, platforms: list[str], page: int, page_size: int) -> dict:
                return {
                    "items": [
                        {"platform": "ehentai", "id": "111", "title": "无 token", "raw": {}},
                        {
                            "platform": "ehentai",
                            "id": "222",
                            "title": "有 token",
                            "raw": {"token": "abcdef0123"},
                        },
                    ],
                    "errors": [],
                }

        hub = MixedSearchHub()
        provider = InfraComicProvider(lambda: hub)
        hits = await provider.search("test")
        self.assertEqual([hit.title for hit in hits], ["有 token"])
        self.assertEqual(hits[0].key, "infracomic:ehentai:222:abcdef0123")
        self.assertTrue(hub.closed)

        class TokenlessHub(FakeHub):
            async def search(self, keyword: str, platforms: list[str], page: int, page_size: int) -> dict:
                return {
                    "items": [
                        {"platform": "ehentai", "id": "333", "title": "无 token", "raw": {}}
                    ],
                    "errors": [],
                }

        self.assertEqual(await InfraComicProvider(TokenlessHub).search("test"), [])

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
