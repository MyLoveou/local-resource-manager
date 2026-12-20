"""蜜柑计划：番剧附加发现源。元数据仍尽量回落到 Bangumi。"""

# UNVERIFIED: 真实站点联网请求与响应字段未在自动化中实跑（单测注入假响应）；需在有网环境手验。

from __future__ import annotations

import re
from html import unescape
from urllib.parse import urljoin

import httpx

from app.scrape.application.images import normalize_https, unique_https
from app.scrape.application.providers.base import MetadataProvider, ScrapeDetail, SearchHit
from app.scrape.application.http_defaults import http_timeout
from app.settings.application.secrets import mikan_base_url
from app.shared.errors import DownloadError
from app.shared.log import logger
from app.shared.utils.safe_http import public_async_client
from app.shared.utils.ssrf import validate_http_url

_UA = {"User-Agent": "SourceManager/0.1 (local library; metadata scrape)"}
# 搜索结果整块：标题和海报都在 <a> 内部，不能只看锚文本
_ANCHOR = re.compile(
    r'<a\b[^>]*?href=["\']/Home/Bangumi/(\d+)["\'][^>]*>(.*?)</a>',
    re.I | re.S,
)
_AN_TEXT_TITLE = re.compile(
    r'class=["\'][^"\']*\ban-text\b[^"\']*["\'][^>]*\btitle=["\']([^"\']*)',
    re.I,
)
_TITLE_ATTR = re.compile(r'\btitle=["\']([^"\']{1,200})["\']', re.I)
_IMG_SRC = re.compile(r'\bdata-src=["\']([^"\']+)["\']', re.I)
_TAG = re.compile(r"<[^>]+>")
_META_TAG = re.compile(r"<meta\b[^>]*>", re.I)
_META_ATTR = re.compile(r"([a-zA-Z:_-]+)\s*=\s*[\"']([^\"']*)[\"']")
_BGM_SUBJECT = re.compile(r"(?:bgm|bangumi)\.tv/subject/(\d+)", re.I)
_H1 = re.compile(r"<h1[^>]*>([^<]+)</h1>", re.I)


def _anchor_title(block: str) -> str:
    """锚文本常常是空白：标题实际在 an-text 的 title 属性里。"""
    found = _AN_TEXT_TITLE.search(block) or _TITLE_ATTR.search(block)
    if found:
        text = unescape(found.group(1)).strip()
        if text:
            return text
    text = unescape(_TAG.sub(" ", block))
    return re.sub(r"\s+", " ", text).strip()


def parse_search_hits(html: str, query: str, base: str | None = None) -> list[SearchHit]:
    hits: list[SearchHit] = []
    seen: set[str] = set()
    for ident, block in _ANCHOR.findall(html):
        if ident in seen:
            continue
        seen.add(ident)
        title = _anchor_title(block)
        poster: str | None = None
        image = _IMG_SRC.search(block)
        if image and base:
            covers = unique_https([urljoin(base + "/", unescape(image.group(1)))])
            poster = covers[0] if covers else None
        hits.append(
            SearchHit(
                title=title or query,
                key=f"mikan:{ident}",
                source="mikan",
                thumbnail_url=poster,
                relevance=0.4,
            )
        )
        if len(hits) >= 8:
            break
    return hits


def meta_content(html: str, prop: str) -> str | None:
    """取 <meta> 的 content，**不依赖 property/content 的先后顺序**。

    真实页面里 `content` 写在 `property` 前面很常见，按固定顺序匹配会整段漏掉。
    """
    target = prop.lower()
    for tag in _META_TAG.findall(html):
        attrs = {
            key.lower(): unescape(value).strip()
            for key, value in _META_ATTR.findall(tag)
        }
        name = (attrs.get("property") or attrs.get("name") or "").lower()
        if name == target:
            value = attrs.get("content")
            if value:
                return value
    return None


def parse_bangumi_page(html: str, ident: str, base: str) -> tuple[str, str | None, str | None]:
    """返回 title、poster_url、bangumi.tv subject id。"""
    title = meta_content(html, "og:title") or ""
    if not title:
        h1 = _H1.search(html)
        if h1:
            title = unescape(h1.group(1)).strip()
    # 解析不出来就留空：数字 id 不是标题，落库会把资源改名成 "273"
    if not title:
        logger.warning("蜜柑页面未解析出标题 id=%s", ident)
    poster = None
    og_image = meta_content(html, "og:image")
    if og_image:
        poster = normalize_https(urljoin(base + "/", og_image))
    bgm = None
    found = _BGM_SUBJECT.search(html)
    if found:
        bgm = found.group(1)
    return title, poster, bgm


def _request_base() -> str:
    """读取并校验蜜柑基址：可导入设置/环境变量覆盖，发请求前必须过 SSRF 校验。"""
    try:
        return validate_http_url(mikan_base_url()).rstrip("/")
    except DownloadError as exc:
        raise DownloadError(f"蜜柑地址不可用：{exc}", 400) from exc


class MikanProvider(MetadataProvider):
    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    def _headers(self) -> dict[str, str]:
        return dict(_UA)

    async def _get(
        self,
        client: httpx.AsyncClient,
        url: str,
        *,
        params: dict[str, str] | None = None,
    ) -> httpx.Response:
        """手动跟随重定向并逐跳校验，避免公网基址 302 到内网。"""
        current = url
        for _ in range(5):
            res = await client.get(current, params=params, follow_redirects=False)
            if res.status_code not in {301, 302, 303, 307, 308}:
                return res
            location = res.headers.get("location")
            if not location:
                raise RuntimeError("蜜柑地址重定向缺少目标")
            try:
                current = validate_http_url(urljoin(current, location))
            except DownloadError as exc:
                raise DownloadError(f"蜜柑地址重定向不可用：{exc}", 400) from exc
            params = None
        raise RuntimeError("蜜柑地址重定向过多")

    async def search(self, query: str) -> list[SearchHit]:
        q = query.strip()
        if not q:
            return []
        base = _request_base()
        client = self._client or public_async_client(
            url=base,
            timeout=http_timeout(),
            headers=self._headers(),
            follow_redirects=False,
        )
        own = self._client is None
        try:
            res = await self._get(client, f"{base}/Home/Search", params={"searchstr": q})
            res.raise_for_status()
            return parse_search_hits(res.text, q, base)
        finally:
            if own:
                await client.aclose()

    async def detail(self, key: str) -> ScrapeDetail:
        parts = key.split(":")
        if len(parts) != 2 or parts[0] != "mikan" or not parts[1].isdigit():
            raise RuntimeError("无效蜜柑键")
        ident = parts[1]
        base = _request_base()
        client = self._client or public_async_client(
            url=base,
            timeout=http_timeout(),
            headers=self._headers(),
            follow_redirects=False,
        )
        own = self._client is None
        try:
            res = await self._get(client, f"{base}/Home/Bangumi/{ident}")
            res.raise_for_status()
            title, poster, bgm_id = parse_bangumi_page(res.text, ident, base)
        finally:
            if own:
                await client.aclose()
        if bgm_id:
            from app.scrape.application.providers.bangumi import BangumiProvider

            try:
                rich = await BangumiProvider(self._client).detail(f"bangumi:{bgm_id}")
                return ScrapeDetail(
                    title=rich.title or title,
                    synopsis=rich.synopsis,
                    tags=rich.tags,
                    poster_url=rich.poster_url or poster,
                    cover_urls=rich.cover_urls or unique_https([poster]),
                    catalog=rich.catalog,
                    source_ref=f"mikan:{ident};bangumi:{bgm_id}",
                )
            except Exception:
                pass
        covers = unique_https([poster])
        return ScrapeDetail(
            title=title,
            synopsis=None,
            tags=[],
            poster_url=covers[0] if covers else None,
            cover_urls=covers,
            catalog=None,
            source_ref=f"mikan:{ident}",
        )
