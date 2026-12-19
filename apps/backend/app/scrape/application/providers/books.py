"""图书元数据：Google Books 与 Open Library（无需 key）。"""

# UNVERIFIED: 真实站点联网请求与响应字段未在自动化中实跑（单测注入假响应）；需在有网环境手验。

from __future__ import annotations

import html
import re
from urllib.parse import quote

import httpx

from app.library.domain.models import WorkCatalog
from app.scrape.application.providers.base import MetadataProvider, ScrapeDetail, SearchHit
from app.scrape.application.http_defaults import http_timeout

_UA = {"User-Agent": "SourceManager/0.1 (local library; metadata scrape)"}
_TAGS = re.compile(r"<[^>]+>")


def _plain(text: str | None) -> str | None:
    if not text:
        return None
    value = html.unescape(_TAGS.sub(" ", text))
    value = re.sub(r"\s+", " ", value).strip()
    return value or None


def _catalog(
    *,
    title: str,
    authors: list[str],
    date: str | None,
    publisher: str | None,
    identifiers: list[tuple[str, str]],
    image_urls: list[str],
    source: str,
    source_id: str,
) -> WorkCatalog:
    infobox: list[dict[str, object]] = []
    if authors:
        infobox.append({"key": "作者", "value": "、".join(authors)})
    if publisher:
        infobox.append({"key": "出版社", "value": publisher})
    if date:
        infobox.append({"key": "出版日期", "value": date})
    for label, value in identifiers:
        infobox.append({"key": label, "value": value})
    return WorkCatalog(
        original_title=title,
        name_cn=title,
        date=date,
        platform=publisher,
        infobox=infobox,
        image_urls=image_urls,
        source=source,
        source_id=source_id,
    )


class GoogleBooksProvider(MetadataProvider):
    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def search(self, query: str) -> list[SearchHit]:
        q = query.strip()
        if not q:
            return []
        client = self._client or httpx.AsyncClient(timeout=http_timeout(), headers=_UA)
        own = self._client is None
        try:
            res = await client.get(
                "https://www.googleapis.com/books/v1/volumes",
                params={"q": q, "maxResults": 10, "printType": "books"},
            )
            res.raise_for_status()
            payload = res.json()
            hits: list[SearchHit] = []
            for index, item in enumerate(payload.get("items") or []):
                ident = str(item.get("id") or "")
                info = item.get("volumeInfo") or {}
                title = str(info.get("title") or "").strip()
                if not ident or not title:
                    continue
                images = info.get("imageLinks") or {}
                thumb = images.get("thumbnail") or images.get("smallThumbnail")
                if thumb:
                    thumb = thumb.replace("http://", "https://")
                hits.append(
                    SearchHit(
                        title=title,
                        key=f"googlebooks:{ident}",
                        source="googlebooks",
                        thumbnail_url=thumb,
                        relevance=max(0.1, 1.0 - index * 0.05),
                    )
                )
                if len(hits) >= 10:
                    break
            return hits
        finally:
            if own:
                await client.aclose()

    async def detail(self, key: str) -> ScrapeDetail:
        prefix, _, ident = key.partition(":")
        if prefix != "googlebooks" or not ident:
            raise RuntimeError("无效 Google Books 键")
        client = self._client or httpx.AsyncClient(timeout=http_timeout(), headers=_UA)
        own = self._client is None
        try:
            res = await client.get(f"https://www.googleapis.com/books/v1/volumes/{quote(ident)}")
            res.raise_for_status()
            info = (res.json() or {}).get("volumeInfo") or {}
            title = str(info.get("title") or "").strip()
            if not title:
                raise RuntimeError("Google Books 条目缺少标题")
            authors = [str(name) for name in info.get("authors") or [] if str(name).strip()]
            date = str(info.get("publishedDate") or "") or None
            publisher = str(info.get("publisher") or "") or None
            tags = [str(tag) for tag in info.get("categories") or [] if str(tag).strip()]
            images = info.get("imageLinks") or {}
            poster = images.get("thumbnail") or images.get("smallThumbnail")
            if poster:
                poster = poster.replace("http://", "https://")
            identifiers = []
            for item in info.get("industryIdentifiers") or []:
                kind = str(item.get("type") or "")
                value = str(item.get("identifier") or "")
                if kind and value:
                    identifiers.append((kind, value))
            catalog = _catalog(
                title=title,
                authors=authors,
                date=date,
                publisher=publisher,
                identifiers=identifiers,
                image_urls=[poster] if poster else [],
                source="googlebooks",
                source_id=ident,
            )
            return ScrapeDetail(
                title=title,
                synopsis=_plain(str(info.get("description") or "")),
                tags=tags,
                poster_url=poster,
                cover_urls=[poster] if poster else [],
                catalog=catalog,
                source_ref=f"googlebooks:{ident}",
            )
        finally:
            if own:
                await client.aclose()


class OpenLibraryProvider(MetadataProvider):
    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def search(self, query: str) -> list[SearchHit]:
        q = query.strip()
        if not q:
            return []
        client = self._client or httpx.AsyncClient(timeout=http_timeout(), headers=_UA)
        own = self._client is None
        try:
            # Open Library 的 q 至少要求 3 个字符，短中文书名（如“三体”）会被 422。
            # 书名检索本身就用 title，短查询走 title 才能覆盖中文两字标题。
            params: dict[str, object] = {
                "limit": 10,
                "fields": "key,title,author_name,first_publish_year,cover_i",
            }
            if len(q) < 3:
                params["title"] = q
            else:
                params["q"] = q
            res = await client.get("https://openlibrary.org/search.json", params=params)
            res.raise_for_status()
            hits: list[SearchHit] = []
            for index, doc in enumerate((res.json() or {}).get("docs") or []):
                ident = str(doc.get("key") or "").strip()
                title = str(doc.get("title") or "").strip()
                if not ident or not title:
                    continue
                cover = doc.get("cover_i")
                thumb = f"https://covers.openlibrary.org/b/id/{cover}-M.jpg" if cover else None
                hits.append(
                    SearchHit(
                        title=title,
                        key=f"openlibrary:{ident}",
                        source="openlibrary",
                        thumbnail_url=thumb,
                        relevance=max(0.1, 1.0 - index * 0.05),
                    )
                )
                if len(hits) >= 10:
                    break
            return hits
        finally:
            if own:
                await client.aclose()

    async def detail(self, key: str) -> ScrapeDetail:
        prefix, _, ident = key.partition(":")
        if prefix != "openlibrary" or not ident.startswith("/works/"):
            raise RuntimeError("无效 Open Library 键")
        client = self._client or httpx.AsyncClient(timeout=http_timeout(), headers=_UA)
        own = self._client is None
        try:
            res = await client.get(f"https://openlibrary.org{ident}.json")
            res.raise_for_status()
            payload = res.json() or {}
            title = str(payload.get("title") or "").strip()
            if not title:
                raise RuntimeError("Open Library 条目缺少标题")
            authors: list[str] = []
            for entry in payload.get("authors") or []:
                name = entry.get("name") if isinstance(entry, dict) else None
                if name:
                    authors.append(str(name))
            description = payload.get("description")
            if isinstance(description, dict):
                description = description.get("value")
            covers = payload.get("covers") or []
            cover = covers[0] if covers else None
            poster = f"https://covers.openlibrary.org/b/id/{cover}-L.jpg" if cover else None
            subjects = [
                str(subject) for subject in payload.get("subjects") or [] if str(subject).strip()
            ][:8]
            catalog = _catalog(
                title=title,
                authors=authors,
                date=None,
                publisher=None,
                identifiers=[],
                image_urls=[poster] if poster else [],
                source="openlibrary",
                source_id=ident,
            )
            return ScrapeDetail(
                title=title,
                synopsis=_plain(str(description or "")),
                tags=subjects,
                poster_url=poster,
                cover_urls=[poster] if poster else [],
                catalog=catalog,
                source_ref=f"openlibrary:{ident}",
            )
        finally:
            if own:
                await client.aclose()
