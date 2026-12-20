"""音频封面/艺术家头像：本机图片校验、库内副本原子写入与手动移除。"""

from __future__ import annotations

import os
from pathlib import Path, PureWindowsPath
from typing import Any
from uuid import uuid4

from PIL import Image, UnidentifiedImageError

from app.library.application.packages.resource_package import default_library_store
from app.library.domain.audio import (
    AudioAlbumDetail,
    AudioAlbumNotFoundError,
    AudioArtistDetail,
    AudioArtistNotFoundError,
    AudioImageError,
)
from app.library.infrastructure.orm_audio import AudioAlbumRow, AudioArtistRow
from app.shared.config import settings
from app.shared.fs.file_ops import FileOps
from app.shared.runtime_paths import LibraryPathError, resolve_library_path
from app.shared.utils.time import db_now

MAX_AUDIO_IMAGE_BYTES = 15 * 1024 * 1024
_SUFFIXES = {".jpg": ".jpg", ".jpeg": ".jpg", ".png": ".png", ".webp": ".webp"}
_FORMATS = {"JPEG", "PNG", "WEBP"}


class AudioAssetRepositoryMixin:
    _session: Any

    def _audio_store_root(self) -> Path:
        return default_library_store(settings.db_path).resolve()

    def _validate_audio_image(self, raw_path: str) -> tuple[Path, str]:
        text = (raw_path or "").strip()
        if not text:
            raise AudioImageError("图片路径为空")
        try:
            source = Path(text).expanduser().resolve()
        except (OSError, RuntimeError) as exc:
            raise AudioImageError("图片路径无效") from exc
        if not source.is_file():
            raise AudioImageError("图片文件不存在")
        suffix = _SUFFIXES.get(source.suffix.lower())
        if suffix is None:
            raise AudioImageError("仅支持 jpg、jpeg、png、webp 图片")
        try:
            size = source.stat().st_size
        except OSError as exc:
            raise AudioImageError("无法读取图片文件") from exc
        if size <= 0:
            raise AudioImageError("图片文件为空")
        if size > MAX_AUDIO_IMAGE_BYTES:
            raise AudioImageError("图片不能超过 15 MB")
        try:
            with Image.open(source) as image:
                if (image.format or "").upper() not in _FORMATS:
                    raise AudioImageError("仅支持 JPEG、PNG、WebP 图片")
                image.verify()
        except AudioImageError:
            raise
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
            raise AudioImageError("图片内容无效或已损坏") from exc
        return source, suffix

    def _copy_audio_image(self, source: Path, relative_dir: str, suffix: str) -> tuple[Path, str]:
        store = self._audio_store_root()
        target_dir = (store / relative_dir).resolve()
        if not target_dir.is_relative_to(store):
            raise AudioImageError("图片目标目录无效")
        target = target_dir / f"image-{uuid4().hex}{suffix}"
        part = target.with_name(target.name + ".part")
        ops = FileOps()
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            ops.copy(source, part)
            os.replace(part, target)
        except Exception as exc:
            part.unlink(missing_ok=True)
            target.unlink(missing_ok=True)
            raise AudioImageError("图片复制失败") from exc
        return target, target.relative_to(store).as_posix()

    def _resolve_audio_image(self, raw: str | None, relative_dir: str) -> Path | None:
        if not raw or Path(raw).is_absolute() or PureWindowsPath(raw).is_absolute():
            return None
        try:
            store = self._audio_store_root()
            allowed_dir = (store / relative_dir).resolve()
            target = resolve_library_path(raw).resolve()
        except (LibraryPathError, OSError, ValueError):
            return None
        if not target.is_relative_to(allowed_dir) or not target.is_file():
            return None
        return target

    def _delete_audio_image(self, raw: str | None, relative_dir: str) -> None:
        target = self._resolve_audio_image(raw, relative_dir)
        if target is None:
            return
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass

    async def set_audio_album_cover(self, album_id: int, path: str) -> AudioAlbumDetail:
        if await self.get_audio_album(album_id) is None:
            raise AudioAlbumNotFoundError("音频专辑不存在")
        row = await self._session.get(AudioAlbumRow, album_id)
        if row is None:
            raise AudioAlbumNotFoundError("音频专辑不存在")
        source, suffix = self._validate_audio_image(path)
        target, relative = self._copy_audio_image(source, f"audio/albums/{album_id}", suffix)
        old = row.cover_path
        row.cover_path = relative
        row.updated_at = db_now()
        row.revision += 1
        try:
            await self._session.commit()
        except Exception:
            await self._session.rollback()
            target.unlink(missing_ok=True)
            raise
        if old != relative:
            self._delete_audio_image(old, f"audio/albums/{album_id}")
        detail = await self.get_audio_album(album_id)
        if detail is None:
            raise AudioAlbumNotFoundError("音频专辑不存在")
        return detail

    async def remove_audio_album_cover(self, album_id: int) -> AudioAlbumDetail:
        if await self.get_audio_album(album_id) is None:
            raise AudioAlbumNotFoundError("音频专辑不存在")
        row = await self._session.get(AudioAlbumRow, album_id)
        if row is None:
            raise AudioAlbumNotFoundError("音频专辑不存在")
        old = row.cover_path
        if old is not None:
            row.cover_path = None
            row.updated_at = db_now()
            row.revision += 1
            await self._session.commit()
            self._delete_audio_image(old, f"audio/albums/{album_id}")
        detail = await self.get_audio_album(album_id)
        if detail is None:
            raise AudioAlbumNotFoundError("音频专辑不存在")
        return detail

    async def get_audio_album_cover_path(self, album_id: int) -> Path | None:
        if await self.get_audio_album(album_id) is None:
            return None
        row = await self._session.get(AudioAlbumRow, album_id)
        return None if row is None else self._resolve_audio_image(
            row.cover_path, f"audio/albums/{album_id}"
        )

    async def set_audio_artist_image(self, artist_id: int, path: str) -> AudioArtistDetail:
        if await self.get_audio_artist(artist_id) is None:
            raise AudioArtistNotFoundError("音频艺术家不存在")
        row = await self._session.get(AudioArtistRow, artist_id)
        if row is None:
            raise AudioArtistNotFoundError("音频艺术家不存在")
        source, suffix = self._validate_audio_image(path)
        target, relative = self._copy_audio_image(source, f"audio/artists/{artist_id}", suffix)
        old = row.image_path
        row.image_path = relative
        row.updated_at = db_now()
        try:
            await self._session.commit()
        except Exception:
            await self._session.rollback()
            target.unlink(missing_ok=True)
            raise
        if old != relative:
            self._delete_audio_image(old, f"audio/artists/{artist_id}")
        detail = await self.get_audio_artist(artist_id)
        if detail is None:
            raise AudioArtistNotFoundError("音频艺术家不存在")
        return detail

    async def remove_audio_artist_image(self, artist_id: int) -> AudioArtistDetail:
        if await self.get_audio_artist(artist_id) is None:
            raise AudioArtistNotFoundError("音频艺术家不存在")
        row = await self._session.get(AudioArtistRow, artist_id)
        if row is None:
            raise AudioArtistNotFoundError("音频艺术家不存在")
        old = row.image_path
        if old is not None:
            row.image_path = None
            row.updated_at = db_now()
            await self._session.commit()
            self._delete_audio_image(old, f"audio/artists/{artist_id}")
        detail = await self.get_audio_artist(artist_id)
        if detail is None:
            raise AudioArtistNotFoundError("音频艺术家不存在")
        return detail

    async def get_audio_artist_image_path(self, artist_id: int) -> Path | None:
        if await self.get_audio_artist(artist_id) is None:
            return None
        row = await self._session.get(AudioArtistRow, artist_id)
        return None if row is None else self._resolve_audio_image(
            row.image_path, f"audio/artists/{artist_id}"
        )
