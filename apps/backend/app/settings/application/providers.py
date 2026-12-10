"""内置抓取渠道的插件清单与就绪状态。"""

from __future__ import annotations

from app.scrape.application import providers as scrape_providers
from app.settings.application.schemas import ProviderStatus


def provider_catalog(flags: dict[str, bool], tmdb_key: str) -> list[ProviderStatus]:
    """把内置 provider 的 manifest 暴露为同一份可枚举契约。"""
    catalog: list[ProviderStatus] = []
    for manifest in scrape_providers.provider_manifests():
        enabled = flags.get(manifest.id, True)
        if not enabled:
            status = "disabled"
        elif "apiKey" in manifest.config_keys and not tmdb_key:
            status = "needs_config"
        else:
            status = "ready"
        catalog.append(
            ProviderStatus(
                id=manifest.id,
                name=manifest.name,
                version=manifest.version,
                api_version=manifest.api_version,
                description=manifest.description,
                resource_types=[item.value for item in manifest.resource_types],
                config_keys=list(manifest.config_keys),
                builtin=manifest.builtin,
                enabled=enabled,
                status=status,
            )
        )
    return catalog
