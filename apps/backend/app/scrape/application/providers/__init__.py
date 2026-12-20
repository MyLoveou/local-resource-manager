"""按资源类型选择发现源。同一类型可有多个渠道。"""

from collections.abc import Mapping
from dataclasses import dataclass

from app.library.domain.models import ResourceType
from app.scrape.application.providers.avcode import AvCodeProvider
from app.scrape.application.providers.bangumi import BangumiProvider
from app.scrape.application.providers.base import MetadataProvider
from app.scrape.application.providers.bilibili import BilibiliProvider
from app.scrape.application.providers.books import GoogleBooksProvider, OpenLibraryProvider
from app.scrape.application.providers.infra_comics import InfraComicProvider
from app.scrape.application.providers.infra_novels import InfraNovelProvider
from app.scrape.application.providers.javbus import JavBusProvider
from app.scrape.application.providers.manifest import ProviderManifest
from app.scrape.application.providers.mangadex import MangaDexProvider
from app.scrape.application.providers.mikan import MikanProvider
from app.scrape.application.providers.musicbrainz import MusicBrainzProvider
from app.scrape.application.providers.tmdb import TmdbProvider

_PROVIDERS: dict[str, type[MetadataProvider]] = {
    "tmdb": TmdbProvider,
    "bangumi": BangumiProvider,
    "mikan": MikanProvider,
    "bilibili": BilibiliProvider,
    "googlebooks": GoogleBooksProvider,
    "openlibrary": OpenLibraryProvider,
    "avcode": AvCodeProvider,
    "javbus": JavBusProvider,
    "mangadex": MangaDexProvider,
    "infra": InfraNovelProvider,
    "infracomic": InfraComicProvider,
    "musicbrainz": MusicBrainzProvider,
}

_MANIFESTS: dict[str, ProviderManifest] = {
    "tmdb": ProviderManifest(
        id="tmdb",
        name="TMDB",
        version="1",
        api_version=1,
        resource_types=(ResourceType.VIDEO, ResourceType.MOVIE),
        config_keys=("apiKey",),
        description="电影与剧集元数据",
    ),
    "bangumi": ProviderManifest(
        id="bangumi",
        name="Bangumi",
        version="1",
        api_version=1,
        resource_types=(ResourceType.ANIME, ResourceType.COMIC, ResourceType.GAME),
        description="动画、漫画与游戏的通用元数据",
    ),
    "mikan": ProviderManifest(
        id="mikan",
        name="Mikan",
        version="1",
        api_version=1,
        resource_types=(ResourceType.ANIME,),
        description="动画资源与字幕组",
    ),
    "bilibili": ProviderManifest(
        id="bilibili",
        name="哔哩哔哩",
        version="1",
        api_version=1,
        resource_types=(ResourceType.VIDEO, ResourceType.MOVIE),
        description="视频与影视条目",
    ),
    "googlebooks": ProviderManifest(
        id="googlebooks",
        name="Google Books",
        version="1",
        api_version=1,
        resource_types=(ResourceType.NOVEL,),
        description="图书元数据",
    ),
    "openlibrary": ProviderManifest(
        id="openlibrary",
        name="Open Library",
        version="1",
        api_version=1,
        resource_types=(ResourceType.NOVEL,),
        description="开放图书元数据",
    ),
    "avcode": ProviderManifest(
        id="avcode",
        name="AV 番号",
        version="1",
        api_version=1,
        resource_types=(ResourceType.AV,),
        description="本地番号识别与片商/发行日兜底",
    ),
    "javbus": ProviderManifest(
        id="javbus",
        name="JavBus",
        version="1",
        api_version=1,
        resource_types=(ResourceType.AV,),
        description="AV 封面、演员、类别与发行信息",
    ),
    "mangadex": ProviderManifest(
        id="mangadex",
        name="MangaDex",
        version="1",
        api_version=1,
        resource_types=(ResourceType.COMIC,),
        description="漫画标题、作者、标签与封面",
    ),
    "infra": ProviderManifest(
        id="infra",
        name="中文网文（infra）",
        version="1",
        api_version=1,
        resource_types=(ResourceType.NOVEL,),
        description="番茄、起点、刺猬猫的本地元数据渠道",
    ),
    "infracomic": ProviderManifest(
        id="infracomic",
        name="漫画（infra）",
        version="1",
        api_version=1,
        resource_types=(ResourceType.COMIC,),
        description="禁漫、E-Hentai、nhentai 的本地元数据渠道",
    ),
    "musicbrainz": ProviderManifest(
        id="musicbrainz",
        name="MusicBrainz",
        version="1",
        api_version=1,
        resource_types=(ResourceType.AUDIO,),
        description="音频专辑的开放元数据（CC0）",
    ),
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


def provider_manifests() -> tuple[ProviderManifest, ...]:
    return tuple(_MANIFESTS[key] for key in _PROVIDERS)


def manifest_for(key: str) -> ProviderManifest:
    manifest = _MANIFESTS.get(key)
    if manifest is None:
        raise RuntimeError("未知元数据来源")
    return manifest


@dataclass(frozen=True)
class ScrapeRoute:
    providers: tuple[str, ...]
    enqueue_after_import: bool


_SCRAPE_ROUTES = {
    ResourceType.VIDEO: ScrapeRoute(("tmdb", "bilibili"), enqueue_after_import=True),
    ResourceType.MOVIE: ScrapeRoute(("tmdb", "bilibili"), enqueue_after_import=True),
    ResourceType.ANIME: ScrapeRoute(("bangumi", "mikan"), enqueue_after_import=True),
    ResourceType.AV: ScrapeRoute(("javbus", "avcode"), enqueue_after_import=False),
    ResourceType.NOVEL: ScrapeRoute(("infra", "googlebooks", "openlibrary"), enqueue_after_import=False),
    ResourceType.COMIC: ScrapeRoute(("mangadex", "infracomic", "bangumi"), enqueue_after_import=True),
    ResourceType.GAME: ScrapeRoute(("bangumi",), enqueue_after_import=False),
    ResourceType.AUDIO: ScrapeRoute(("musicbrainz",), enqueue_after_import=False),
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
