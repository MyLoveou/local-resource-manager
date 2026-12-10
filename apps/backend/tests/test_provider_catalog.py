from app.settings.application.providers import provider_catalog
from app.scrape.application.providers import enabled_providers


def _flags() -> dict[str, bool]:
    return {key: True for key in enabled_providers()}


def test_provider_catalog_exposes_manifest_and_readiness() -> None:
    catalog = {item.id: item for item in provider_catalog(_flags(), "")}

    assert catalog["tmdb"].status == "needs_config"
    assert catalog["tmdb"].config_keys == ["apiKey"]
    assert catalog["tmdb"].resource_types == ["video", "movie"]
    assert catalog["javbus"].status == "ready"
    assert catalog["javbus"].builtin is True


def test_provider_catalog_marks_disabled_and_configured() -> None:
    flags = _flags()
    flags["javbus"] = False
    catalog = {item.id: item for item in provider_catalog(flags, "tmdb-key")}

    assert catalog["tmdb"].status == "ready"
    assert catalog["javbus"].status == "disabled"
    assert catalog["javbus"].enabled is False
