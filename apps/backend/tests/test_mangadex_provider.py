"""MangaDex 漫画元数据解析。"""

from __future__ import annotations

import unittest

import httpx

from app.library.domain.models import ResourceType
from app.scrape.application.providers import enqueue_after_import, providers_for
from app.scrape.application.providers.mangadex import MangaDexProvider

MANGA = {
    "id": "1f2e3d4c-0000-4000-8000-000000000001",
    "type": "manga",
    "attributes": {
        "title": {"en": "The Summer We Met", "ja": "夏に出会った"},
        "altTitles": [{"zh": "那年夏天"}, {"ja": "夏に出会った"}],
        "description": {
            "zh": "两个人在夏日小镇相遇。\n\n[作者主页](https://example.com)",
            "en": "Two people meet in a summer town.",
        },
        "status": "completed",
        "year": 2024,
        "lastChapter": "12",
        "originalLanguage": "ja",
        "tags": [
            {"attributes": {"name": {"en": "Romance", "zh": "恋爱"}}},
            {"attributes": {"name": {"en": "Drama"}}},
        ],
    },
    "relationships": [
        {
            "id": "cover-1",
            "type": "cover_art",
            "attributes": {"fileName": "cover-file.jpg"},
        },
        {"id": "author-1", "type": "author", "attributes": {"name": "Aoi"}},
        {"id": "artist-1", "type": "artist", "attributes": {"name": "Mika"}},
    ],
}

SEARCH = {"result": "ok", "data": [MANGA, {**MANGA, "id": "second", "attributes": {}}]}


class MangaDexProviderTest(unittest.IsolatedAsyncioTestCase):
    async def test_search_and_detail(self) -> None:
        seen: list[httpx.URL] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request.url)
            if request.url.path == "/manga":
                assert request.url.params["title"] == "那年夏天"
                assert request.url.params.get_list("includes[]") == [
                    "cover_art",
                    "author",
                    "artist",
                ]
                return httpx.Response(200, json=SEARCH)
            return httpx.Response(200, json={"data": MANGA})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = MangaDexProvider(client)
            hits = await provider.search("那年夏天")
            detail = await provider.detail(hits[0].key)

        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].title, "那年夏天")
        self.assertEqual(
            hits[0].thumbnail_url,
            "https://uploads.mangadex.org/covers/"
            "1f2e3d4c-0000-4000-8000-000000000001/cover-file.jpg.256.jpg",
        )
        self.assertEqual(detail.title, "那年夏天")
        self.assertEqual(detail.synopsis, "两个人在夏日小镇相遇。\n\n作者主页")
        self.assertEqual(detail.tags, ["恋爱", "Drama"])
        self.assertEqual(detail.source_ref, f"mangadex:{MANGA['id']}")
        self.assertEqual(
            detail.poster_url,
            "https://uploads.mangadex.org/covers/"
            "1f2e3d4c-0000-4000-8000-000000000001/cover-file.jpg.512.jpg",
        )
        self.assertIn({"key": "作者", "value": "Aoi"}, detail.catalog.infobox)  # type: ignore[union-attr]
        self.assertIn({"key": "作画", "value": "Mika"}, detail.catalog.infobox)  # type: ignore[union-attr]
        self.assertIn("那年夏天", detail.catalog.aliases)  # type: ignore[union-attr]

    async def test_route_prefers_mangadex(self) -> None:
        names = [type(provider).__name__ for provider in providers_for(ResourceType.COMIC)]
        self.assertEqual(names[0], "MangaDexProvider")
        self.assertIn("BangumiProvider", names)
        self.assertTrue(enqueue_after_import(ResourceType.COMIC))
