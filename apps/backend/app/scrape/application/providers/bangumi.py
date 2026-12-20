"""Bangumi 直连（番剧）。"""

# UNVERIFIED: 真实站点联网请求与响应字段未在自动化中实跑（单测注入假响应）；需在有网环境手验。

from __future__ import annotations

import re
from urllib.parse import quote

import httpx

from app.scrape.application.images import unique_https
from app.scrape.application.providers.base import MetadataProvider, ScrapeDetail, SearchHit
from app.scrape.application.http_defaults import http_timeout
from app.settings.application.secrets import bangumi_token
from app.library.domain.models import WorkCatalog

_UA = {"User-Agent": "SourceManager/0.1 (local library; metadata scrape)"}
# 用户直接贴的条目：链接或 bangumi:123 前缀；纯数字不当 id（“86” 是作品名）
_SUBJECT_URL = re.compile(r"(?:bgm|bangumi)\.tv/subject/(\d+)", re.I)
_SUBJECT_KEY = re.compile(r"^(?:bgm|bangumi):(\d+)$", re.I)


def extract_subject_id(text: str) -> str | None:
    """从条目链接 / bangumi:123 里取 subject id。"""
    raw = (text or "").strip()
    found = _SUBJECT_KEY.match(raw)
    if found:
        return found.group(1)
    found = _SUBJECT_URL.search(raw)
    return found.group(1) if found else None


def _aliases_from_infobox(infobox: list[object]) -> list[str]:
    names: list[str] = []
    for item in infobox:
        if not isinstance(item, dict):
            continue
        key = str(item.get("key") or "")
        if key not in ("别名", "英文名", "日文名"):
            continue
        value = item.get("value")
        if isinstance(value, str) and value.strip():
            names.append(value.strip())
        elif isinstance(value, list):
            for piece in value:
                if isinstance(piece, dict) and piece.get("v"):
                    names.append(str(piece["v"]).strip())
                elif isinstance(piece, str) and piece.strip():
                    names.append(piece.strip())
    return [n for n in names if n]


class BangumiProvider(MetadataProvider):
    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    def _headers(self) -> dict[str, str]:
        headers = dict(_UA)
        token = bangumi_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    async def search(self, query: str) -> list[SearchHit]:
        q = query.strip()
        if not q:
            return []
        client = self._client or httpx.AsyncClient(timeout=http_timeout(), headers=self._headers())
        own = self._client is None
        try:
            # 贴的是条目链接/id 时直接取那一条，不再猜关键词
            direct = extract_subject_id(q)
            if direct:
                try:
                    detail = await self._subject(client, direct)
                except Exception:
                    return []
                return [
                    SearchHit(
                        title=detail.title,
                        key=f"bangumi:{direct}",
                        source="bangumi",
                        thumbnail_url=detail.poster_url,
                        relevance=1.0,
                    )
                ]
            url = f"https://api.bgm.tv/search/subject/{quote(q)}"
            res = await client.get(url, params={"type": 2, "responseGroup": "small", "max_results": 10})
            res.raise_for_status()
            payload = res.json()
            rows = payload.get("list") if isinstance(payload, dict) else payload
            hits: list[SearchHit] = []
            for index, row in enumerate(rows or []):
                ident = row.get("id")
                if ident is None:
                    continue
                name = (row.get("name_cn") or row.get("name") or "").strip()
                images = row.get("images") or {}
                thumb = unique_https(
                    [images.get("large"), images.get("common"), images.get("small")]
                )
                hits.append(
                    SearchHit(
                        title=name or q,
                        key=f"bangumi:{ident}",
                        source="bangumi",
                        thumbnail_url=thumb[0] if thumb else None,
                        # 按命中顺序递减：subject id 不是相关度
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
        parts = key.split(":")
        if len(parts) != 2 or parts[0] != "bangumi" or not parts[1].isdigit():
            raise RuntimeError("无效 Bangumi 键")
        client = self._client or httpx.AsyncClient(timeout=http_timeout(), headers=self._headers())
        own = self._client is None
        try:
            return await self._subject(client, parts[1])
        finally:
            if own:
                await client.aclose()

    async def _subject(self, client: httpx.AsyncClient, ident: str) -> ScrapeDetail:
        res = await client.get(f"https://api.bgm.tv/v0/subjects/{ident}")
        res.raise_for_status()
        data = res.json()
        title = (data.get("name_cn") or data.get("name") or ident).strip()
        tags = [str(t.get("name")) for t in (data.get("tags") or []) if t.get("name")][:20]
        images = data.get("images") or {}
        covers = unique_https(
            [
                images.get("large"),
                images.get("common"),
                images.get("medium"),
                images.get("small"),
            ]
        )
        rating = data.get("rating") or {}
        score = rating.get("score")
        infobox = [row for row in (data.get("infobox") or []) if isinstance(row, dict)]
        catalog = WorkCatalog(
            original_title=(data.get("name") or None),
            name_cn=(data.get("name_cn") or None),
            date=(data.get("date") or None),
            platform=(data.get("platform") or None),
            eps=data.get("eps"),
            total_episodes=data.get("total_episodes"),
            site_score=float(score) if score is not None else None,
            infobox=infobox,
            aliases=_aliases_from_infobox(infobox),
            image_urls=covers,
            source="bangumi",
            source_id=str(ident),
        )
        return ScrapeDetail(
            title=title,
            synopsis=(data.get("summary") or None),
            tags=tags,
            poster_url=covers[0] if covers else None,
            cover_urls=covers,
            catalog=catalog,
            source_ref=f"bangumi:{ident}",
        )
