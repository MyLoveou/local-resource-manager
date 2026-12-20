from app.library.domain.models import ResourceType
from app.scrape.application.providers import (
    _PROVIDERS,
    manifest_for,
    provider_manifests,
)


def test_every_provider_has_a_manifest() -> None:
    manifests = {manifest.id: manifest for manifest in provider_manifests()}
    assert set(manifests) == set(_PROVIDERS)
    for key, manifest in manifests.items():
        assert manifest.id == key
        assert manifest.api_version == 1
        assert manifest.resource_types


def test_manifest_declares_supported_types() -> None:
    assert ResourceType.COMIC in manifest_for("bangumi").resource_types
    assert ResourceType.GAME in manifest_for("bangumi").resource_types
    assert ResourceType.AV in manifest_for("avcode").resource_types
    assert ResourceType.NOVEL in manifest_for("googlebooks").resource_types
