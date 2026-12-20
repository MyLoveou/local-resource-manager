"""图书元数据：Google Books 与 Open Library 的解析与作者回填。"""

from __future__ import annotations

import unittest

import httpx

from app.library.domain.models import WorkCatalog
from app.scrape.application.apply import up_from_catalog
from app.scrape.application.providers.books import GoogleBooksProvider, OpenLibraryProvider

GOOGLE_SEARCH = {
    "items": [
        {
            "id": "abc",
            "volumeInfo": {
                "title": "三体",
                "authors": ["刘慈欣"],
                "imageLinks": {"thumbnail": "http://books.google.com/cover.jpg"},
            },
        },
        {"id": "def", "volumeInfo": {"title": "三体 II"}},
    ]
}

GOOGLE_DETAIL = {
    "id": "abc",
    "volumeInfo": {
        "title": "三体",
        "subtitle": "地球往事",
        "authors": ["刘慈欣"],
        "description": "<p>地球文明与三体文明的碰撞。</p>",
        "publishedDate": "2008-01",
        "publisher": "重庆出版社",
        "categories": ["科幻"],
        "imageLinks": {"thumbnail": "http://books.google.com/cover.jpg"},
        "industryIdentifiers": [{"type": "ISBN_13", "identifier": "9787536692930"}],
    },
}

OPENLIBRARY_SEARCH = {
    "docs": [
        {"key": "/works/OL1W", "title": "The Three-Body Problem", "cover_i": 42},
        {"key": "/works/OL2W", "title": "No Cover"},
    ]
}

OPENLIBRARY_DETAIL = {
    "title": "The Three-Body Problem",
    "authors": [{"name": "Cixin Liu"}],
    "description": {"value": "A first contact story."},
    "covers": [42],
    "subjects": ["Science fiction", "Aliens"],
}


class GoogleBooksTest(unittest.IsolatedAsyncioTestCase):
    async def test_search_and_detail(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/volumes"):
                assert request.url.params["q"] == "三体"
                return httpx.Response(200, json=GOOGLE_SEARCH)
            return httpx.Response(200, json=GOOGLE_DETAIL)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = GoogleBooksProvider(client)
            hits = await provider.search("三体")
            self.assertEqual([hit.key for hit in hits], ["googlebooks:abc", "googlebooks:def"])
            self.assertEqual(hits[0].thumbnail_url, "https://books.google.com/cover.jpg")
            detail = await provider.detail("googlebooks:abc")

        self.assertEqual(detail.title, "三体")
        self.assertEqual(detail.synopsis, "地球文明与三体文明的碰撞。")
        self.assertEqual(detail.tags, ["科幻"])
        self.assertEqual(detail.catalog.original_title, "三体")  # type: ignore[union-attr]
        self.assertIn({"key": "作者", "value": "刘慈欣"}, detail.catalog.infobox)  # type: ignore[union-attr]
        self.assertEqual(detail.source_ref, "googlebooks:abc")


class OpenLibraryTest(unittest.IsolatedAsyncioTestCase):
    async def test_short_query_uses_title_search(self) -> None:
        seen: list[httpx.URL] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request.url)
            return httpx.Response(200, json={"docs": []})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OpenLibraryProvider(client)
            hits = await provider.search("三体")

        self.assertEqual(hits, [])
        self.assertEqual(seen[0].params.get("title"), "三体")
        self.assertNotIn("q", seen[0].params)

    async def test_search_and_detail(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/search.json":
                return httpx.Response(200, json=OPENLIBRARY_SEARCH)
            return httpx.Response(200, json=OPENLIBRARY_DETAIL)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OpenLibraryProvider(client)
            hits = await provider.search("three body")
            self.assertEqual(hits[0].key, "openlibrary:/works/OL1W")
            self.assertEqual(
                hits[0].thumbnail_url, "https://covers.openlibrary.org/b/id/42-M.jpg"
            )
            detail = await provider.detail("openlibrary:/works/OL1W")

        self.assertEqual(detail.title, "The Three-Body Problem")
        self.assertEqual(detail.synopsis, "A first contact story.")
        self.assertEqual(detail.tags[0], "Science fiction")
        self.assertIn({"key": "作者", "value": "Cixin Liu"}, detail.catalog.infobox)  # type: ignore[union-attr]
        self.assertEqual(detail.poster_url, "https://covers.openlibrary.org/b/id/42-L.jpg")


class NovelJobSearchTest(unittest.IsolatedAsyncioTestCase):
    async def test_novel_job_search_uses_book_providers(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import patch

        from app.library.domain.models import ResourceType
        from app.scrape.application import jobs

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=GOOGLE_SEARCH)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = GoogleBooksProvider(client)
            resource = SimpleNamespace(type=ResourceType.NOVEL, title="三体")
            with patch.object(jobs, "providers_for", return_value=[provider]):
                hits = await jobs._search_channels(resource, "三体")  # noqa: SLF001
        self.assertEqual([hit.key for hit in hits], ["googlebooks:abc", "googlebooks:def"])


class AuthorFallbackTest(unittest.TestCase):
    def test_novel_routes_to_book_providers(self) -> None:
        from app.library.domain.models import ResourceType
        from app.scrape.application.providers import providers_for

        names = [type(provider).__name__ for provider in providers_for(ResourceType.NOVEL)]
        self.assertEqual(
            names, ["InfraNovelProvider", "GoogleBooksProvider", "OpenLibraryProvider"]
        )

    def test_author_and_original_work_count_as_author(self) -> None:
        catalog = WorkCatalog(
            original_title="三体",
            name_cn="三体",
            infobox=[{"key": "作者", "value": "刘慈欣"}],
        )
        self.assertEqual(up_from_catalog(catalog), "刘慈欣")
        catalog.infobox = [{"key": "原作", "value": "刘慈欣"}]
        self.assertEqual(up_from_catalog(catalog), "刘慈欣")
