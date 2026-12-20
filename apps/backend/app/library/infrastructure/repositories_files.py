"""File-row writer shared by the resource repository."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.library.infrastructure.orm import FileRow
from app.shared.runtime_paths import to_stored_library_path
from app.shared.utils.time import db_now


class ResourceFileWriterMixin:
    """Writes library file rows without growing the main repository module."""

    _session: AsyncSession

    async def add_file(
        self,
        resource_id: int,
        *,
        path: str,
        sha256: str | None,
        size: int | None,
        format_: str | None,
        role: str,
        duration: float | None = None,
        width: int | None = None,
        height: int | None = None,
        codec: str | None = None,
        fps: float | None = None,
        bitrate: int | None = None,
        audio_codec: str | None = None,
        audio_channels: int | None = None,
        audio_language: str | None = None,
        exif_taken_at: str | None = None,
        exif_lat: float | None = None,
        exif_lng: float | None = None,
        exif_camera: str | None = None,
        exif_lens: str | None = None,
        exif_iso: int | None = None,
        exif_aperture: str | None = None,
        exif_shutter: str | None = None,
        icc_profile: str | None = None,
        color_space: str | None = None,
        dominant_color: str | None = None,
        commit: bool = True,
    ) -> FileRow:
        """写入库内文件行。"""
        row = FileRow(
            resource_id=resource_id,
            path=to_stored_library_path(path),
            sha256=sha256,
            size=size,
            format=format_,
            role=role,
            duration=duration,
            width=width,
            height=height,
            codec=codec,
            fps=fps,
            bitrate=bitrate,
            audio_codec=audio_codec,
            audio_channels=audio_channels,
            audio_language=audio_language,
            exif_taken_at=exif_taken_at,
            exif_lat=exif_lat,
            exif_lng=exif_lng,
            exif_camera=exif_camera,
            exif_lens=exif_lens,
            exif_iso=exif_iso,
            exif_aperture=exif_aperture,
            exif_shutter=exif_shutter,
            icc_profile=icc_profile,
            color_space=color_space,
            dominant_color=dominant_color,
            created_at=db_now(),
        )
        self._session.add(row)
        if commit:
            await self._session.commit()
        else:
            await self._session.flush()
        await self._session.refresh(row)
        return row
