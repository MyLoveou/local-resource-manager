"""音频歌词：优先读取主文件同目录的 .lrc / .vtt，其次读取音频内嵌歌词标签。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.infrastructure.orm import FileRow, ResourceRow
from app.shared.db.db import get_session
from app.shared.log import logger
from app.shared.models import StrictApiModel

try:  # pragma: no cover - requirements 已声明；打包缺依赖时退化为仅 sidecar
    import mutagen
except ImportError:  # pragma: no cover
    mutagen = None  # type: ignore[assignment]

router = APIRouter(prefix='/library', tags=['library'])

_MAX_BYTES = 512 * 1024
_SIDECARS = ('.lrc', '.vtt')
# FLAC/OGG 的 Vorbis 注释键与 MP4 的 ©lyr atom；统一转小写后比较。
_EMBEDDED_KEYS = frozenset({'lyrics', 'unsyncedlyrics', '\xa9lyr'})


class LyricsResponse(StrictApiModel):
    format: str
    content: str
    source: str = 'file'


def _decode(raw: bytes) -> str:
    for encoding in ('utf-8-sig', 'utf-8', 'gb18030'):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode('utf-8', errors='replace')


def _find_sidecar(audio: Path) -> Path | None:
    for suffix in _SIDECARS:
        candidate = audio.with_suffix(suffix)
        if candidate.is_file():
            return candidate
        upper = audio.with_suffix(suffix.upper())
        if upper.is_file():
            return upper
    return None


def _first_text(value: Any) -> str | None:
    """取第一段非空文本；兼容 mutagen 不同版本里 str / list 的帧文本形态。"""
    if isinstance(value, str):
        return value if value.strip() else None
    if isinstance(value, (list, tuple)):
        for item in value:
            text = _first_text(item)
            if text:
                return text
    return None


def _id3_lyrics(tags: Any) -> str | None:
    """ID3 USLT 帧；多语言帧按出现顺序取第一个非空文本。"""
    getall = getattr(tags, 'getall', None)
    if not callable(getall):
        return None
    try:
        frames = getall('USLT')
    except Exception:  # noqa: BLE001 - 标签损坏按无歌词处理
        return None
    for frame in frames:
        text = _first_text(getattr(frame, 'text', None))
        if text:
            return text
    return None


def _keyed_lyrics(tags: Any) -> str | None:
    """键值型内嵌歌词：FLAC/OGG LYRICS、UNSYNCEDLYRICS，MP4/M4A ©lyr。"""
    items = getattr(tags, 'items', None)
    if not callable(items):
        return None
    try:
        pairs = list(items())
    except Exception:  # noqa: BLE001 - 标签损坏按无歌词处理
        return None
    for key, value in pairs:
        if str(key).lower() in _EMBEDDED_KEYS:
            text = _first_text(value)
            if text:
                return text
    return None


def _embedded_lyrics(path: Path) -> str | None:
    """读取音频内嵌歌词；解析失败一律返回 None，不让接口 500。"""
    if mutagen is None or not path.is_file():
        return None
    try:
        audio = mutagen.File(str(path))
        tags = getattr(audio, 'tags', None) if audio is not None else None
        if not tags:
            return None
        return _id3_lyrics(tags) or _keyed_lyrics(tags)
    except Exception as exc:  # noqa: BLE001 - 格式不支持/标签损坏都退化为无内嵌歌词
        logger.debug('读取内嵌歌词失败 %s: %s', path, exc)
        return None


@router.get('/resources/{resource_id}/lyrics', response_model=LyricsResponse)
async def get_lyrics(
    resource_id: int, session: AsyncSession = Depends(get_session)
) -> LyricsResponse:
    resource = await session.get(ResourceRow, resource_id)
    if resource is None or resource.type != 'audio':
        raise HTTPException(status_code=404, detail='音频不存在')
    path = (
        await session.execute(
            select(FileRow.path)
            .where(FileRow.resource_id == resource_id, FileRow.role == 'primary')
            .order_by(FileRow.id)
            .limit(1)
        )
    ).scalar_one_or_none()
    if not path:
        raise HTTPException(status_code=404, detail='该音频没有主文件')

    audio = Path(str(path))
    sidecar = _find_sidecar(audio)
    if sidecar is not None:
        content = _decode(sidecar.read_bytes())
        return LyricsResponse(
            format='vtt' if sidecar.suffix.lower() == '.vtt' else 'lrc',
            content=content[:_MAX_BYTES],
            source='file',
        )

    content = _embedded_lyrics(audio)
    if content is None:
        raise HTTPException(status_code=404, detail='该音频没有歌词')
    return LyricsResponse(format='lrc', content=content[:_MAX_BYTES], source='embedded')
