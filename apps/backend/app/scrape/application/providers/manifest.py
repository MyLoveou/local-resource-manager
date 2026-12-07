"""Provider manifest：把内置发现源描述成可枚举的插件元数据。

外部插件宿主尚未实现；本模块先统一内置 provider 的标识、能力范围和配置键，
后续注册表/设置页可以按同一份 manifest 渲染与校验。
"""

from __future__ import annotations

from dataclasses import dataclass

from app.library.domain.models import ResourceType


@dataclass(frozen=True)
class ProviderManifest:
    id: str
    name: str
    version: str
    api_version: int
    resource_types: tuple[ResourceType, ...]
    config_keys: tuple[str, ...] = ()
    builtin: bool = True
    description: str = ""
