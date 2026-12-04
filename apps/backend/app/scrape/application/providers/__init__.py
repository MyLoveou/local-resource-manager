"""按资源类型选择发现源。同一类型可有多个渠道。"""

from dataclasses import dataclass

from app.library.domain.models import ResourceType
from app.scrape.application.providers.bangumi import BangumiProvider
from app.scrape.application.providers.base import MetadataProvider
from app.scrape.application.providers.bilibili import BilibiliProvider
from app.scrape.application.providers.mikan import MikanProvider
from app.scrape.application.providers.tmdb import TmdbProvider

_PROVIDERS: dict[str, type[MetadataProvider]] = {
    "tmdb": TmdbProvider,
    "bangumi": BangumiProvider,
    "mikan": MikanProvider,
    "bilibili": BilibiliProvider,
}


@dataclass(frozen=True)
class ScrapeRoute:
    providers: tuple[str, ...]
    enqueue_after_import: bool


_SCRAPE_ROUTES = {
    ResourceType.VIDEO: ScrapeRoute(("tmdb", "bilibili"), enqueue_after_import=True),
    ResourceType.ANIME: ScrapeRoute(("bangumi", "mikan"), enqueue_after_import=True),
}


def is_scrapeable(type_: ResourceType) -> bool:
    return type_ in _SCRAPE_ROUTES


def enqueue_after_import(type_: ResourceType) -> bool:
    route = _SCRAPE_ROUTES.get(type_)
    return route is not None and route.enqueue_after_import


def supports_provider(type_: ResourceType, provider: type[MetadataProvider]) -> bool:
    route = _SCRAPE_ROUTES.get(type_)
    return route is not None and any(_PROVIDERS[key] is provider for key in route.providers)


def providers_for(type_: ResourceType) -> list[MetadataProvider]:
    route = _SCRAPE_ROUTES.get(type_)
    if route is None:
        raise RuntimeError("类型不支持获取元数据")
    return [_PROVIDERS[key]() for key in route.providers]


def provider_for(type_: ResourceType) -> MetadataProvider:
    return providers_for(type_)[0]


def provider_for_key(key: str) -> MetadataProvider:
    prefix = (key.split(":", 1)[0] if key else "").lower()
    provider = _PROVIDERS.get(prefix)
    if provider is None:
        raise RuntimeError("未知元数据来源")
    return provider()
