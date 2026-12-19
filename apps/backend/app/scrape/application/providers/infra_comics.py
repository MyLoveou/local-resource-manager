"""漫画元数据：通过本地 infra 包查询禁漫、E-Hentai、nhentai。

MangaDex 由专用 provider 提供（作者、别名与状态字段更全），这里只接入
infra 独有的三个源，避免同一作品在候选里重复出现。只消费搜索与作品
详情，不下载章节或页面正文。
"""

# UNVERIFIED: 真实 infra 渠道联网请求未实跑（单测注入假 hub）；需在装有 infra 依赖且联网的环境手验。

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.library.domain.models import WorkCatalog
from app.scrape.application.providers.base import MetadataProvider, ScrapeDetail, SearchHit

KEY_PREFIX = "infracomic"
PLATFORMS = ("jmcomic", "ehentai", "nhentai")
PLATFORM_LABELS = {
    "jmcomic": "禁漫天堂",
    "ehentai": "E-Hentai",
    "nhentai": "nhentai",
}


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _int(value: Any) -> int | None:
    try:
        return int(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _relevance(title: str, query: str) -> float:
    title_l = title.casefold().strip()
    query_l = query.casefold().strip()
    if not query_l:
        return 0.0
    if title_l == query_l:
        return 1.0
    if title_l.startswith(query_l):
        return 0.9
    if query_l in title_l:
        return 0.8
    return 0.2


def _raw(item: dict[str, Any]) -> dict[str, Any]:
    raw = item.get("raw")
    return raw if isinstance(raw, dict) else {}


def _tags(item: dict[str, Any]) -> list[str]:
    values: list[str] = []
    raw = item.get("tags")
    if isinstance(raw, (list, tuple, set)):
        values.extend(_text(part) for part in raw)
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result


def _aliases(item: dict[str, Any], title: str) -> list[str]:
    value = _text(_raw(item).get("title_jpn"))
    return [value] if value and value != title else []


def _catalog(
    platform: str, comic_id: str, item: dict[str, Any], title: str
) -> WorkCatalog:
    infobox: list[dict[str, object]] = []
    creator = _text(item.get("creator"))
    if creator:
        infobox.append({"key": "作者", "value": creator})
    infobox.append({"key": "平台", "value": PLATFORM_LABELS.get(platform, platform)})
    extra = item.get("extra") if isinstance(item.get("extra"), dict) else {}
    category = extra.get("category")
    if isinstance(category, dict):
        category = _text(category.get("title"))
    else:
        category = _text(category)
    if category:
        infobox.append({"key": "分类", "value": category})
    stats = item.get("stats") if isinstance(item.get("stats"), dict) else {}
    status = _text(stats.get("status"))
    if status:
        infobox.append({"key": "状态", "value": status})
    pages = _int(stats.get("pages"))
    if pages:
        infobox.append({"key": "页数", "value": str(pages)})
    language = _text(extra.get("language"))
    if language:
        infobox.append({"key": "语言", "value": language})
    url = _text(item.get("url"))
    if url:
        infobox.append({"key": "来源页", "value": url})
    cover = _text(item.get("cover")) or None
    return WorkCatalog(
        original_title=title,
        name_cn=title,
        platform=PLATFORM_LABELS.get(platform, platform),
        infobox=infobox,
        aliases=_aliases(item, title),
        image_urls=[cover] if cover else [],
        source=KEY_PREFIX,
        source_id=f"{platform}:{comic_id}",
    )


def _key(platform: str, item: dict[str, Any]) -> str | None:
    comic_id = _text(item.get("id"))
    if not comic_id:
        return None
    if platform == "ehentai":
        token = _text(_raw(item).get("token"))
        if not token:
            return None
        return f"{KEY_PREFIX}:{platform}:{comic_id}:{token}"
    return f"{KEY_PREFIX}:{platform}:{comic_id}"


class InfraComicProvider(MetadataProvider):
    """本地 infra 漫画渠道，不直接访问站点。"""

    def __init__(self, hub_factory: Callable[[], Any] | None = None) -> None:
        self._hub_factory = hub_factory

    def _open(self) -> Any:
        if self._hub_factory is not None:
            return self._hub_factory()
        from infra.platforms.comics import Comics

        return Comics()

    @staticmethod
    async def _close(hub: Any) -> None:
        close = getattr(hub, "aclose", None)
        if close is not None:
            await close()

    async def search(self, query: str) -> list[SearchHit]:
        q = query.strip()[:200]
        if not q:
            return []
        hub: Any = None
        try:
            hub = self._open()
            payload = await hub.search(q, platforms=list(PLATFORMS), page=1, page_size=10)
        except Exception as exc:  # infra 的异常类型在可选依赖里，不能静态导入
            raise RuntimeError(f"infra 漫画搜索失败：{exc}") from exc
        finally:
            if hub is not None:
                await self._close(hub)
        if not isinstance(payload, dict):
            raise RuntimeError(
                f"infra 漫画搜索返回格式异常：期望对象，实际为 {type(payload).__name__}"
            )
        candidates: list[tuple[float, int, SearchHit]] = []
        for index, item in enumerate(payload.get("items") or []):
            if not isinstance(item, dict):
                continue
            platform = _text(item.get("platform"))
            title = _text(item.get("title"))
            key = _key(platform, item) if platform in PLATFORMS else None
            if not title or not key:
                continue
            cover = _text(item.get("cover")) or None
            score = _relevance(title, q) - index * 0.001
            candidates.append(
                (
                    score,
                    index,
                    SearchHit(
                        title=title,
                        key=key,
                        source=KEY_PREFIX,
                        thumbnail_url=cover,
                        relevance=score,
                    ),
                )
            )
        candidates.sort(key=lambda row: (row[0], -row[1]), reverse=True)
        hits = [row[2] for row in candidates[:10]]
        if not hits and payload.get("errors"):
            message = "；".join(
                f"{error.get('platform')}: {error.get('message')}"
                for error in payload["errors"]
                if isinstance(error, dict)
            )
            if message:
                raise RuntimeError(f"infra 漫画搜索失败：{message}")
        return hits

    async def detail(self, key: str) -> ScrapeDetail:
        prefix, _, rest = key.partition(":")
        platform, _, comic_id = rest.partition(":")
        token = ""
        if comic_id and ":" in comic_id:
            comic_id, _, token = comic_id.partition(":")
        if prefix != KEY_PREFIX or platform not in PLATFORMS or not comic_id:
            raise RuntimeError("无效 infra 漫画键")
        hub: Any = None
        try:
            hub = self._open()
            extra = {"token": token} if token else {}
            payload = await hub.detail(platform, comic_id, **extra)
        except Exception as exc:
            raise RuntimeError(f"infra 漫画详情失败：{exc}") from exc
        finally:
            if hub is not None:
                await self._close(hub)
        if not isinstance(payload, dict):
            raise RuntimeError(
                f"infra 漫画详情返回格式异常：期望对象，实际为 {type(payload).__name__}"
            )
        item = payload.get("item")
        if not isinstance(item, dict):
            raise RuntimeError("infra 漫画条目不存在")
        raw = _raw(item)
        title = (
            _text(item.get("title"))
            or _text(raw.get("title_jpn"))
            or _text(raw.get("title"))
        )
        if not title:
            raise RuntimeError("infra 漫画条目缺少标题")
        cover = _text(item.get("cover")) or None
        synopsis = _text(item.get("description")) or None
        return ScrapeDetail(
            title=title,
            synopsis=synopsis,
            tags=_tags(item),
            poster_url=cover,
            cover_urls=[cover] if cover else [],
            catalog=_catalog(platform, comic_id, item, title),
            source_ref=f"{KEY_PREFIX}:{platform}:{comic_id}",
        )
