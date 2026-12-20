"""音频组织仓储组合根：拆分逻辑见 import / queries / writes 三个 mixin。"""

from __future__ import annotations

from app.library.infrastructure.repositories_audio_import import AudioImportRepositoryMixin
from app.library.infrastructure.repositories_audio_metadata import AudioMetadataRepositoryMixin
from app.library.infrastructure.repositories_audio_assets import AudioAssetRepositoryMixin
from app.library.infrastructure.repositories_audio_queries import AudioQueryRepositoryMixin
from app.library.infrastructure.repositories_audio_timeline import AudioTimelineRepositoryMixin
from app.library.infrastructure.repositories_audio_writes import AudioWriteRepositoryMixin
from app.library.infrastructure.repositories_resources import (
    ResourceRepository as _BaseResourceRepository,
)


class ResourceRepository(
    AudioAssetRepositoryMixin,
    AudioImportRepositoryMixin,
    AudioQueryRepositoryMixin,
    AudioTimelineRepositoryMixin,
    AudioMetadataRepositoryMixin,
    AudioWriteRepositoryMixin,
    _BaseResourceRepository,
):
    """兼容原 ResourceRepository API，并增加音频组织能力。"""


__all__ = ["ResourceRepository"]
