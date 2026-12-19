"""MangaDex 漫画元数据（公开 API，无需 key）。"""

# UNVERIFIED: 真实站点联网请求与响应字段未在自动化中实跑（单测注入假响应）；需在有网环境手验。

from __future__ import annotations

import html
import re
from urllib.parse import quote

import httpx

from app.library.domain.models import WorkCatalog
from app.scrape.application.providers.base import MetadataProvider, ScrapeDetail, SearchHit
from app.scrape.application.http_defaults import http_timeout

_UA = {"User-Agent": "SourceManager/0.4.4 (local library; metadata scrape)"}
_API = "https://api.mangadex.org"
_UPLOADS = "https://uploads.mangadex.org"
_LOCALES = ("zh", "zh-hans", "zh-hk", "en", "ja", "ko")
_TAGS = re.compile(r"<[^>]+>")
_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_STATUS = {
    "ongoing": "连载中",
    "completed": "已完结",
    "hiatus": "休载",
    "cancelled": "已取消",
}


def _localized(values: dict[str, str] | None) -> str:
    for key in _LOCALES:
        value = (values or {}).get(key)
        if value and value.strip():
            return value.strip()
    for value in (values or {}).values():
        if value and value.strip():
            return value.strip()
    return ""


def _plain(text: str | None) -> str | None:
    if not text:
        return None
    value = html.unescape(_LINK.sub(r"\1", text))
    value = _TAGS.sub(" ", value)
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip() or None


def _cover_url(manga_id: str, attributes: dict[str, str] | None) -> str | None:
    file_name = (attributes or {}).get("fileName")
    if not file_name:
        return None
    return f"{_UPLOADS}/covers/{manga_id}/{file_name}.512.jpg"


def _thumbnail_url(manga_id: str, attributes: dict[str, str] | None) -> str | None:
    file_name = (attributes or {}).get("fileName")
    if not file_name:
        return None
    return f"{_UPLOADS}/covers/{manga_id}/{file_name}.256.jpg"


def _relationships(data: dict[str, object], kind: str) -> list[dict[str, object]]:
    rows = data.get("relationships") or []
    if not isinstance(rows, list):
        return []
    return [
        row
        for row in rows
        if isinstance(row, dict) and row.get("type") == kind
    ]


def _cover(data: dict[str, object]) -> dict[str, str] | None:
    for row in _relationships(data, "cover_art"):
        attributes = row.get("attributes")
        if isinstance(attributes, dict):
            return {str(key): str(value) for key, value in attributes.items()}
    return None


def _people(data: dict[str, object], kind: str) -> list[str]:
    names: list[str] = []
    for row in _relationships(data, kind):
        attributes = row.get("attributes")
        if not isinstance(attributes, dict):
            continue
        name = str(attributes.get("name") or "").strip()
        if name and name not in names:
            names.append(name)
    return names


def _attributes(data: dict[str, object]) -> dict[str, object]:
    attributes = data.get("attributes")
    return attributes if isinstance(attributes, dict) else {}


def _tags(data: dict[str, object]) -> list[str]:
    names: list[str] = []
    for tag in _attributes(data).get("tags") or []:
        if not isinstance(tag, dict):
            continue
        attrs = tag.get("attributes")
        if not isinstance(attrs, dict):
            continue
        name = _localized(attrs.get("name") if isinstance(attrs.get("name"), dict) else {})
        if name and name not in names:
            names.append(name)
    return names[:24]


def _title(data: dict[str, object]) -> str:
    attrs = _attributes(data)
    maps: list[dict[str, str]] = []
    primary = attrs.get("title")
    if isinstance(primary, dict):
        maps.append({str(key): str(value) for key, value in primary.items()})
    for alias in attrs.get("altTitles") or []:
        if isinstance(alias, dict):
            maps.append({str(key): str(value) for key, value in alias.items()})
    for locale in _LOCALES:
        for mapping in maps:
            value = mapping.get(locale)
            if value and value.strip():
                return value.strip()
    for mapping in maps:
        value = _localized(mapping)
        if value:
            return value
    return ""


def _aliases(data: dict[str, object]) -> list[str]:
    aliases: list[str] = []
    for alias in _attributes(data).get("altTitles") or []:
        if not isinstance(alias, dict):
            continue
        value = _localized(alias)
        if value and value not in aliases:
            aliases.append(value)
    return aliases


def _catalog(data: dict[str, object], title: str) -> WorkCatalog:
    attrs = _attributes(data)
    authors = _people(data, "author")
    artists = _people(data, "artist")
    year = attrs.get("year")
    status = _STATUS.get(str(attrs.get("status") or ""), str(attrs.get("status") or ""))
    last_chapter = str(attrs.get("lastChapter") or "").strip()
    infobox: list[dict[str, object]] = []
    if authors:
        infobox.append({"key": "作者", "value": "、".join(authors)})
    if artists:
        infobox.append({"key": "作画", "value": "、".join(artists)})
    if status:
        infobox.append({"key": "状态", "value": status})
    if year:
        infobox.append({"key": "年份", "value": str(year)})
    if last_chapter:
        infobox.append({"key": "话数", "value": last_chapter})
    cover = _cover(data)
    image = _cover_url(str(data.get("id") or ""), cover)
    return WorkCatalog(
        original_title=title,
        name_cn=title,
        date=str(year) if year else None,
        platform="MangaDex",
        infobox=infobox,
        aliases=_aliases(data),
        image_urls=[image] if image else [],
        source="mangadex",
        source_id=str(data.get("id") or ""),
    )


class MangaDexProvider(MetadataProvider):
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
                f"{_API}/manga",
                params=[
                    ("title", q),
                    ("limit", "10"),
                    ("includes[]", "cover_art"),
                    ("includes[]", "author"),
                    ("includes[]", "artist"),
                ],
            )
            res.raise_for_status()
            payload = res.json()
            hits: list[SearchHit] = []
            for index, row in enumerate(payload.get("data") or []):
                if not isinstance(row, dict):
                    continue
                ident = str(row.get("id") or "")
                title = _title(row)
                if not ident or not title:
                    continue
                hits.append(
                    SearchHit(
                        title=title,
                        key=f"mangadex:{ident}",
                        source="mangadex",
                        thumbnail_url=_thumbnail_url(ident, _cover(row)),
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
        if prefix != "mangadex" or not ident:
            raise RuntimeError("无效 MangaDex 键")
        client = self._client or httpx.AsyncClient(timeout=http_timeout(), headers=_UA)
        own = self._client is None
        try:
            res = await client.get(
                f"{_API}/manga/{quote(ident)}",
                params=[
                    ("includes[]", "cover_art"),
                    ("includes[]", "author"),
                    ("includes[]", "artist"),
                ],
            )
            res.raise_for_status()
            data = (res.json() or {}).get("data")
            if not isinstance(data, dict):
                raise RuntimeError("MangaDex 条目不存在")
            title = _title(data)
            if not title:
                raise RuntimeError("MangaDex 条目缺少标题")
            cover = _cover(data)
            poster = _cover_url(ident, cover)
            attrs = _attributes(data)
            description = attrs.get("description")
            synopsis = _plain(
                _localized(description if isinstance(description, dict) else {})
            )
            return ScrapeDetail(
                title=title,
                synopsis=synopsis,
                tags=_tags(data),
                poster_url=poster,
                cover_urls=[poster] if poster else [],
                catalog=_catalog(data, title),
                source_ref=f"mangadex:{ident}",
            )
        finally:
            if own:
                await client.aclose()
