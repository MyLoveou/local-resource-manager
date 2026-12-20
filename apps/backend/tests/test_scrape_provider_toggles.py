"""渠道开关：关闭后不选择、不自动入队、显式调用给出可读错误。"""

import pytest

from app.library.domain.models import ResourceType
from app.scrape.application import providers
from app.scrape.application.providers.bilibili import BilibiliProvider


@pytest.fixture(autouse=True)
def _reset_providers():
    providers.configure(None)
    yield
    providers.configure(None)


def test_disable_all_video_providers_blocks_selection():
    providers.configure({"tmdb": False, "bilibili": False})

    assert providers.enqueue_after_import(ResourceType.VIDEO) is False
    with pytest.raises(RuntimeError, match="没有启用的元数据渠道"):
        providers.providers_for(ResourceType.VIDEO)


def test_one_enabled_provider_is_selected():
    providers.configure({"tmdb": False, "bilibili": True})

    selected = providers.providers_for(ResourceType.VIDEO)

    assert len(selected) == 1
    assert isinstance(selected[0], BilibiliProvider)
    assert providers.enqueue_after_import(ResourceType.VIDEO) is True


def test_disabled_provider_key_is_rejected():
    providers.configure({"tmdb": False})

    with pytest.raises(RuntimeError, match="已关闭"):
        providers.provider_for_key("tmdb:550")


def test_configure_none_restores_defaults():
    providers.configure({"tmdb": False})
    providers.configure(None)

    assert providers.enabled_providers() == providers.DEFAULT_ENABLED
