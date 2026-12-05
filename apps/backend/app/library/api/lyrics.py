"""音频歌词：读取主文件同目录的 .lrc / .vtt 文本。"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.infrastructure.orm import FileRow, ResourceRow
from app.shared.db.db import get_session
from app.shared.models import StrictApiModel

router = APIRouter(prefix='/library', tags=['library'])

_MAX_BYTES = 512 * 1024
_SIDECARS = ('.lrc', '.vtt')


class LyricsResponse(StrictApiModel):
    format: str
    content: str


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
    sidecar = _find_sidecar(Path(str(path)))
    if sidecar is None:
        raise HTTPException(status_code=404, detail='该音频没有歌词文件')
    raw = sidecar.read_bytes()
    content = _decode(raw)
    if len(content) > _MAX_BYTES:
        content = content[:_MAX_BYTES]
    return LyricsResponse(
        format='vtt' if sidecar.suffix.lower() == '.vtt' else 'lrc',
        content=content,
    )
