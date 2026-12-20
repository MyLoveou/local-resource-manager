"""JavBus AV 元数据：按番号取标题、发行日、片商、演员、类别与封面。

页面需要年龄确认。带 ``age=verified; dv=1`` cookie 时可绕过确认页直接拿到详情；
搜索页仍可能被年龄墙拦截，所以发现阶段只用本地番号解析，详情阶段才发请求。
"""

# UNVERIFIED: 真实站点联网请求与响应字段未在自动化中实跑（单测注入假响应）；需在有网环境手验。

from __future__ import annotations

import html as html_lib
import re
from urllib.parse import urljoin

import httpx

from app.library.domain.av_metadata import AvMetadata, merge_catalog, parse_av_name
from app.library.domain.models import WorkCatalog
from app.scrape.application.providers.base import MetadataProvider, ScrapeDetail, SearchHit
from app.scrape.application.http_defaults import http_timeout

BASE_URL = "https://www.javbus.com"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "zh-CN,zh;q=0.9,ja;q=0.8",
    "Cookie": "age=verified; dv=1",
}
_AGE_MARKERS = ("driver-verify", "age verification", "年龄确认", "年齡確認")
_ACTOR_BLOCK = re.compile(r'<a class="avatar-box"[^>]*>(.*?)</a>', re.S)
_ACTOR_NAME = re.compile(r"<span[^>]*>(.*?)</span>", re.S)


def _clean(fragment: str) -> str:
    text = re.sub(r"<[^>]+>", " ", fragment or "")
    return re.sub(r"\s+", " ", html_lib.unescape(text)).strip()


def _search(html: str, pattern: str, flags: int = re.S) -> str:
    match = re.search(pattern, html, flags)
    return _clean(match.group(1)) if match else ""


def _unique(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for raw in items:
        value = raw.strip()
        if not value or value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result


def _normalize_cover(value: str) -> str | None:
    clean = (value or "").strip()
    if not clean:
        return None
    if clean.startswith("//"):
        clean = f"https:{clean}"
    absolute = urljoin(f"{BASE_URL}/", clean)
    return absolute if absolute.startswith(("http://", "https://")) else None


def _title_from_h3(html: str, code: str, actors: list[str]) -> str:
    raw = _search(html, r"<h3[^>]*>(.*?)</h3>")
    if not raw:
        raw = _search(html, r"<title[^>]*>(.*?)</title>")
        raw = re.sub(r"\s*-\s*JavBus\s*$", "", raw, flags=re.I).strip()
    if code:
        raw = re.sub(rf"^\s*{re.escape(code)}\s*", "", raw, flags=re.I)
    if actors:
        suffix = "|".join(re.escape(actor) for actor in actors)
        raw = re.sub(rf"(?:\s+(?:{suffix}))+\s*$", "", raw)
    return raw.strip(" -_　")


def _parse_people(html: str) -> list[str]:
    people: list[str] = []
    for block in _ACTOR_BLOCK.findall(html):
        name = _search(block, r"<span[^>]*>(.*?)</span>")
        if not name:
            name = _search(block, r'title="([^"]+)"')
        if name:
            people.append(name)
    return _unique(people)


def parse_detail(html: str, code: str) -> ScrapeDetail:
    """解析详情页。独立成函数，便于用真实页面片段做回归测试。"""
    normalized = code.strip().upper()
    actors = _parse_people(html)
    title = _title_from_h3(html, normalized, actors)
    release_date = _search(html, r"發行日期:\s*</span>\s*(?:<[^>]+>\s*)*([0-9]{4}-[0-9]{2}-[0-9]{2})")
    length = _search(html, r"長度:\s*</span>\s*(?:<[^>]+>\s*)*(\d+)\s*分鐘")
    director = _search(html, r"導演:\s*</span>\s*<a[^>]*>(.*?)</a>")
    studio = _search(html, r"製作商:\s*</span>\s*<a[^>]*>(.*?)</a>")
    label = _search(html, r"發行商:\s*</span>\s*<a[^>]*>(.*?)</a>")
    genres = _unique(
        _clean(item)
        for item in re.findall(r'<span class="genre">.*?<a[^>]*>(.*?)</a>', html, re.S)
    )
    cover = _normalize_cover(
        _search(html, r'<a[^>]+class="bigImage"[^>]+href="([^"]+)"')
        or _search(html, r'<a[^>]+class="bigImage"[^>]*>.*?<img[^>]+src="([^"]+)"')
        or _search(html, r'<img[^>]+id="video_jacket_img"[^>]+src="([^"]+)"')
    )
    if not title:
        meta = _search(html, r'<meta[^>]+name="description"[^>]+content="([^"]+)"')
        meta = re.sub(r"^.*?[\)）]\s*", "", meta)
        title = meta or normalized

    infobox: list[dict[str, object]] = []
    for key, value in (
        ("AV号", normalized),
        ("番号", normalized),
        ("番剧名称", title),
        ("发行日期", release_date),
        ("片商", studio),
        ("发行商", label),
        ("导演", director),
        ("演员", "、".join(actors)),
        ("类别", "、".join(genres)),
        ("时长", f"{length} 分钟" if length else ""),
    ):
        if value:
            infobox.append({"key": key, "value": value})

    catalog = WorkCatalog(
        original_title=title,
        date=release_date or None,
        platform=(label or studio) or None,
        infobox=infobox,
        aliases=[normalized],
        image_urls=[cover] if cover else [],
        source="javbus",
        source_id=normalized,
    )
    return ScrapeDetail(
        title=title,
        synopsis=None,
        tags=genres,
        poster_url=cover,
        cover_urls=[cover] if cover else [],
        catalog=catalog,
        source_ref=f"javbus:{normalized}",
    )


async def _fetch(code: str) -> str:
    last_error: Exception | None = None
    for _attempt in range(2):
        try:
            async with httpx.AsyncClient(
                headers=_HEADERS, timeout=http_timeout(), follow_redirects=True
            ) as client:
                response = await client.get(f"{BASE_URL}/{code}")
            response.raise_for_status()
            final_url = str(response.url).lower()
            content = response.content
            text = content.decode("utf-8", errors="replace")
            if "\ufffd" in text:
                for encoding in ("big5", "gb18030"):
                    try:
                        text = content.decode(encoding)
                        break
                    except UnicodeDecodeError:
                        continue
            if any(marker in final_url for marker in _AGE_MARKERS) or any(
                marker in text[:4000].lower() for marker in _AGE_MARKERS
            ):
                raise RuntimeError("JavBus 年龄验证未通过，请检查网络或稍后重试")
            return text
        except (httpx.TransportError, httpx.HTTPStatusError) as exc:
            last_error = exc
    raise RuntimeError(f"JavBus 请求失败：{last_error}") from last_error


class JavBusProvider(MetadataProvider):
    async def search(self, query: str) -> list[SearchHit]:
        metadata = parse_av_name(query)
        if not metadata.code:
            return []
        title = metadata.title or metadata.code
        return [
            SearchHit(
                title=title,
                key=f"javbus:{metadata.code}",
                source="javbus",
                relevance=0.95,
            )
        ]

    async def detail(self, key: str) -> ScrapeDetail:
        prefix, _, raw_code = key.partition(":")
        code = raw_code.strip().upper()
        if prefix != "javbus" or not code:
            raise RuntimeError("JavBus 候选无效")
        if not parse_av_name(code).code:
            raise RuntimeError("JavBus 需要有效番号")
        return parse_detail(await _fetch(code), code)


def local_catalog(metadata: AvMetadata) -> WorkCatalog | None:
    """本地番号兜底，供无网络时仍能写入番号/发行日/片商。"""
    if not metadata.code:
        return None
    return merge_catalog(None, metadata)
