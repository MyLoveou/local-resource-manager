"""中文网文元数据：通过本地 infra 包查询番茄/起点/刺猬猫。

只 consumption 搜索与书籍详情，不下载目录或正文。
"""

# UNVERIFIED: 真实 infra 渠道联网请求未实跑（单测注入假 hub）；需在装有 infra 依赖且联网的环境手验。

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.library.domain.models import WorkCatalog
from app.scrape.application.providers.base import MetadataProvider, ScrapeDetail, SearchHit

PLATFORMS = ("fanqie", "qidian", "ciweimao")
PLATFORM_LABELS = {
    "fanqie": "番茄小说",
    "qidian": "起点中文网",
    "ciweimao": "刺猬猫",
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


def _tags(item: dict[str, Any]) -> list[str]:
    values: list[str] = []
    for key in ("tags", "category"):
        raw = item.get(key)
        if isinstance(raw, str):
            values.extend(part.strip() for part in raw.split(","))
        elif isinstance(raw, (list, tuple, set)):
            values.extend(_text(part) for part in raw)
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result


def _catalog(platform: str, book_id: str, item: dict[str, Any], title: str) -> WorkCatalog:
    infobox: list[dict[str, object]] = []
    author = _text(item.get("author"))
    if author:
        infobox.append({"key": "作者", "value": author})
    infobox.append({"key": "平台", "value": PLATFORM_LABELS.get(platform, platform)})
    status = _text(item.get("status"))
    if status:
        infobox.append({"key": "状态", "value": status})
    words = _int(item.get("word_count"))
    if words:
        infobox.append({"key": "字数", "value": f"{words:,}"})
    category = _text(item.get("category"))
    if category:
        infobox.append({"key": "分类", "value": category})
    cover = _text(item.get("cover")) or None
    return WorkCatalog(
        original_title=title,
        name_cn=title,
        platform=PLATFORM_LABELS.get(platform, platform),
        infobox=infobox,
        image_urls=[cover] if cover else [],
        source="infra",
        source_id=f"{platform}:{book_id}",
    )


class InfraNovelProvider(MetadataProvider):
    """本地 infra 网文渠道，不直接访问站点。"""

    def __init__(
        self,
        hub_factory: Callable[[], tuple[Any, list[Any]]] | None = None,
    ) -> None:
        self._hub_factory = hub_factory

    def _open(self) -> tuple[Any, list[Any]]:
        if self._hub_factory is not None:
            return self._hub_factory()
        from infra.platforms.ciweimao.api import CiweimaoAdapter
        from infra.platforms.fanqie.api import FanqieAdapter
        from infra.platforms.novels import Novels
        from infra.platforms.qidian.api import QidianAdapter

        adapters = [FanqieAdapter(), QidianAdapter(), CiweimaoAdapter()]
        return Novels(
            {
                "fanqie": adapters[0],
                "qidian": adapters[1],
                "ciweimao": adapters[2],
            }
        ), adapters

    @staticmethod
    async def _close(adapters: list[Any]) -> None:
        for adapter in adapters:
            close = getattr(adapter, "aclose", None)
            if close is not None:
                await close()

    async def search(self, query: str) -> list[SearchHit]:
        q = query.strip()
        if not q:
            return []
        hub, adapters = self._open()
        try:
            payload = await hub.search(q, platforms=list(PLATFORMS), page=1, page_size=10)
        except Exception as exc:  # infra 的异常类型在可选依赖里，不能静态导入
            raise RuntimeError(f"infra 小说搜索失败：{exc}") from exc
        finally:
            await self._close(adapters)
        candidates: list[tuple[float, int, SearchHit]] = []
        for index, item in enumerate(payload.get("items") or []):
            platform = _text(item.get("platform"))
            book_id = _text(item.get("book_id") or item.get("id"))
            title = _text(item.get("book_name") or item.get("title"))
            if platform not in PLATFORMS or not book_id or not title:
                continue
            cover = _text(item.get("cover")) or None
            score = _relevance(title, q) - index * 0.001
            candidates.append(
                (
                    score,
                    index,
                    SearchHit(
                        title=title,
                        key=f"infra:{platform}:{book_id}",
                        source="infra",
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
                raise RuntimeError(f"infra 小说搜索失败：{message}")
        return hits

    async def _enrich(
        self, hub: Any, platform: str, book_id: str, item: dict[str, Any]
    ) -> dict[str, Any]:
        """详情接口缺简介/封面时，回查一次搜索补全。"""
        title = _text(item.get("book_name") or item.get("title"))
        if not title:
            return item
        try:
            payload = await hub.search(
                title, platforms=[platform], page=1, page_size=10
            )
        except Exception:
            return item
        for candidate in payload.get("items") or []:
            if _text(candidate.get("book_id") or candidate.get("id")) != book_id:
                continue
            for key in ("intro", "abstract", "cover", "status", "word_count", "category"):
                if not item.get(key) and candidate.get(key):
                    item[key] = candidate[key]
            break
        return item

    async def detail(self, key: str) -> ScrapeDetail:
        try:
            prefix, platform, book_id = key.split(":", 2)
        except ValueError as exc:
            raise RuntimeError("无效 infra 小说键") from exc
        if prefix != "infra" or platform not in PLATFORMS or not book_id:
            raise RuntimeError("无效 infra 小说键")
        hub, adapters = self._open()
        try:
            item = dict(await hub.book(platform, book_id))
            if not (_text(item.get("intro") or item.get("abstract")) and item.get("cover")):
                item = await self._enrich(hub, platform, book_id, item)
        except Exception as exc:
            raise RuntimeError(f"infra 小说详情失败：{exc}") from exc
        finally:
            await self._close(adapters)
        title = _text(item.get("book_name") or item.get("title"))
        if not title:
            raise RuntimeError("infra 小说条目缺少标题")
        cover = _text(item.get("cover")) or None
        synopsis = _text(item.get("intro") or item.get("abstract") or item.get("description")) or None
        return ScrapeDetail(
            title=title,
            synopsis=synopsis,
            tags=_tags(item),
            poster_url=cover,
            cover_urls=[cover] if cover else [],
            catalog=_catalog(platform, book_id, item, title),
            source_ref=f"infra:{platform}:{book_id}",
        )
