"""按资源类型选择发现源。同一类型可有多个渠道。"""

from collections.abc import Mapping
from dataclasses import dataclass

from app.library.domain.models import ResourceType
from app.scrape.application.providers.avcode import AvCodeProvider
from app.scrape.application.providers.bangumi import BangumiProvider
from app.scrape.application.providers.base import MetadataProvider
from app.scrape.application.providers.bilibili import BilibiliProvider
from app.scrape.application.providers.books import GoogleBooksProvider, OpenLibraryProvider
from app.scrape.application.providers.mikan import MikanProvider
from app.scrape.application.providers.tmdb import TmdbProvider

_PROVIDERS: dict[str, type[MetadataProvider]] = {
    "tmdb": TmdbProvider,
    "bangumi": BangumiProvider,
    "mikan": MikanProvider,
    "bilibili": BilibiliProvider,
    "googlebooks": GoogleBooksProvider,
    "openlibrary": OpenLibraryProvider,
    "avcode": AvCodeProvider,
}

DEFAULT_ENABLED = {key: True for key in _PROVIDERS}
_ENABLED: dict[str, bool] = dict(DEFAULT_ENABLED)


def configure(enabled: Mapping[str, bool] | None) -> None:
    """更新渠道开关；只接受已知渠道，缺省视为开启。"""
    if not enabled:
        _ENABLED.update(DEFAULT_ENABLED)
        return
    for key in _PROVIDERS:
        _ENABLED[key] = bool(enabled.get(key, True))


def enabled_providers() -> dict[str, bool]:
    return dict(_ENABLED)


def provider_enabled(key: str) -> bool:
    return _ENABLED.get(key, True)


@dataclass(frozen=True)
class ScrapeRoute:
    providers: tuple[str, ...]
    enqueue_after_import: bool


_SCRAPE_ROUTES = {
    ResourceType.VIDEO: ScrapeRoute(("tmdb", "bilibili"), enqueue_after_import=True),
    ResourceType.MOVIE: ScrapeRoute(("tmdb", "bilibili"), enqueue_after_import=True),
    ResourceType.ANIME: ScrapeRoute(("bangumi", "mikan"), enqueue_after_import=True),
    ResourceType.AV: ScrapeRoute(("avcode",), enqueue_after_import=False),
    ResourceType.NOVEL: ScrapeRoute(("googlebooks", "openlibrary"), enqueue_after_import=False),
    ResourceType.COMIC: ScrapeRoute(("bangumi",), enqueue_after_import=False),
    ResourceType.GAME: ScrapeRoute(("bangumi",), enqueue_after_import=False),
}


def is_scrapeable(type_: ResourceType) -> bool:
    return type_ in _SCRAPE_ROUTES


def _route_providers(type_: ResourceType) -> tuple[str, ...]:
    route = _SCRAPE_ROUTES.get(type_)
    if route is None:
        return ()
    return tuple(key for key in route.providers if provider_enabled(key))


def enqueue_after_import(type_: ResourceType) -> bool:
    route = _SCRAPE_ROUTES.get(type_)
    return route is not None and route.enqueue_after_import and bool(_route_providers(type_))


def supports_provider(type_: ResourceType, provider: type[MetadataProvider]) -> bool:
    route = _SCRAPE_ROUTES.get(type_)
    return route is not None and any(_PROVIDERS[key] is provider for key in route.providers)


def providers_for(type_: ResourceType) -> list[MetadataProvider]:
    route = _SCRAPE_ROUTES.get(type_)
    if route is None:
        raise RuntimeError("该资源类型不支持获取元数据")
    keys = _route_providers(type_)
    if not keys:
        raise RuntimeError("没有启用的元数据渠道，请在设置中开启")
    return [_PROVIDERS[key]() for key in keys]


def provider_for(type_: ResourceType) -> MetadataProvider:
    return providers_for(type_)[0]


def provider_for_key(key: str) -> MetadataProvider:
    prefix = (key.split(":", 1)[0] if key else "").lower()
    provider = _PROVIDERS.get(prefix)
    if provider is None:
        raise RuntimeError("未知元数据来源")
    if not provider_enabled(prefix):
        raise RuntimeError("该元数据渠道已关闭")
    return provider()
