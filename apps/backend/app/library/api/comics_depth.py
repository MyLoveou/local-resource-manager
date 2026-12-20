"""漫画阅读深度：笔记、自动拆章、卷封面。"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.api.comics import (
    ComicBookmarkOut,
    ComicChapterOut,
    ComicVolumeCoverOut,
    _chapters,
    _comic_row,
    _pages,
    _volume_covers,
)
from app.library.application.comic_chapters import chunk_chapters, detect_chapters
from app.library.application.ingest.comic_import import recover_comic_source_names
from app.shared.db.db import get_session
from app.shared.models import ApiModel, StrictApiModel

router = APIRouter(tags=['library'])


class ComicBookmarkPatchIn(StrictApiModel):
    note: str | None


class ComicAutoSplitIn(StrictApiModel):
    chunk_size: int | None = Field(default=None, ge=1, le=1000)


class ComicAutoSplitOut(ApiModel):
    mode: str
    reason: str | None = None
    detected: int = 0
    created: int = 0
    skipped: int = 0
    pages: int = 0
    chapters: list[ComicChapterOut] = Field(default_factory=list)
    volume_covers: list[ComicVolumeCoverOut] = Field(default_factory=list)


class ComicVolumeCoverIn(StrictApiModel):
    page: int = Field(ge=0)


@router.patch('/resources/{rid}/comic/bookmarks/{bookmark_id}', response_model=ComicBookmarkOut)
async def patch_comic_bookmark(
    rid: int,
    bookmark_id: int,
    body: ComicBookmarkPatchIn,
    session: AsyncSession = Depends(get_session),
):
    await _comic_row(rid, session)
    found = await session.scalar(
        text('SELECT 1 FROM comic_bookmarks WHERE id = :id AND resource_id = :rid'),
        {'id': bookmark_id, 'rid': rid},
    )
    if not found:
        raise HTTPException(404, '书签不存在')
    note = (body.note or '').strip()[:200] or None
    await session.execute(
        text('UPDATE comic_bookmarks SET note = :note WHERE id = :id AND resource_id = :rid'),
        {'note': note, 'id': bookmark_id, 'rid': rid},
    )
    await session.commit()
    row = (
        await session.execute(
            text(
                'SELECT id, page, note, created_at FROM comic_bookmarks '
                'WHERE id = :id AND resource_id = :rid'
            ),
            {'id': bookmark_id, 'rid': rid},
        )
    ).first()
    assert row is not None
    return ComicBookmarkOut(
        id=int(row.id), page=int(row.page), note=row.note, created_at=row.created_at
    )


async def _stored_page_names(
    rid: int, page_count: int, session: AsyncSession
) -> list[str] | None:
    rows = (
        await session.execute(
            text(
                'SELECT name FROM comic_page_sources '
                'WHERE resource_id = :rid ORDER BY page_index'
            ),
            {'rid': rid},
        )
    ).all()
    if len(rows) == page_count:
        return [str(row.name) for row in rows]
    extra_row = (
        await session.execute(
            text('SELECT extra FROM resources WHERE id = :rid'), {'rid': rid}
        )
    ).first()
    if extra_row is None:
        return None
    try:
        extra = json.loads(extra_row.extra or '{}')
    except (TypeError, json.JSONDecodeError):
        return None
    source = extra.get('importSourcePath') if isinstance(extra, dict) else None
    if not isinstance(source, str) or not source:
        return None
    names = await asyncio.to_thread(recover_comic_source_names, Path(source))
    if not names or len(names) != page_count:
        return None
    # 旧库恢复成功后写回，之后源文件被移走也能幂等识别。
    await session.execute(
        text('DELETE FROM comic_page_sources WHERE resource_id = :rid'), {'rid': rid}
    )
    for index, name in enumerate(names):
        await session.execute(
            text(
                'INSERT INTO comic_page_sources (resource_id, page_index, name) '
                'VALUES (:rid, :index, :name)'
            ),
            {'rid': rid, 'index': index, 'name': name},
        )
    return names


@router.post('/resources/{rid}/comic/chapters/auto-split', response_model=ComicAutoSplitOut)
async def auto_split_comic_chapters(
    rid: int,
    body: ComicAutoSplitIn | None = None,
    session: AsyncSession = Depends(get_session),
):
    payload = body or ComicAutoSplitIn()
    await _comic_row(rid, session)
    pages = await _pages(rid, session)
    if not pages:
        raise HTTPException(404, '漫画没有可阅读的页面')
    total = len(pages)
    names = await _stored_page_names(rid, total, session)
    candidates = []
    reason: str | None = None
    if names is not None:
        candidates, reason = detect_chapters(names)
    if candidates:
        mode = 'chapters'
        reason = None
    elif payload.chunk_size is not None:
        candidates = chunk_chapters(total, payload.chunk_size)
        mode = 'fallback'
        reason = None
    else:
        mode = 'none'
        reason = reason or ('no_source_names' if names is None else 'no_markers')

    created = 0
    skipped = 0
    if candidates:
        rows = (
            await session.execute(
                text(
                    'SELECT start_page, end_page FROM comic_chapters '
                    'WHERE resource_id = :rid'
                ),
                {'rid': rid},
            )
        ).all()
        existing = [(int(row.start_page), int(row.end_page)) for row in rows]
        for item in candidates:
            if any(
                not (end < item.start_page or start > item.end_page)
                for start, end in existing
            ):
                skipped += 1
                continue
            await session.execute(
                text(
                    'INSERT INTO comic_chapters '
                    '(resource_id, title, start_page, end_page, volume) '
                    'VALUES (:rid, :title, :start, :end, :volume)'
                ),
                {
                    'rid': rid,
                    'title': item.title,
                    'start': item.start_page,
                    'end': item.end_page,
                    'volume': item.volume,
                },
            )
            existing.append((item.start_page, item.end_page))
            created += 1
    await session.commit()
    return ComicAutoSplitOut(
        mode=mode,
        reason=reason,
        detected=len(candidates),
        created=created,
        skipped=skipped,
        pages=total,
        chapters=await _chapters(rid, session),
        volume_covers=await _volume_covers(rid, pages, session),
    )


@router.put(
    '/resources/{rid}/comic/volume-covers/{volume}', response_model=ComicVolumeCoverOut
)
async def put_comic_volume_cover(
    rid: int,
    volume: int,
    body: ComicVolumeCoverIn,
    session: AsyncSession = Depends(get_session),
):
    if volume < 1:
        raise HTTPException(422, '卷号无效')
    await _comic_row(rid, session)
    pages = await _pages(rid, session)
    if not pages:
        raise HTTPException(404, '漫画没有可阅读的页面')
    exists = await session.scalar(
        text(
            'SELECT 1 FROM comic_chapters '
            'WHERE resource_id = :rid AND volume = :volume LIMIT 1'
        ),
        {'rid': rid, 'volume': volume},
    )
    if not exists:
        raise HTTPException(422, '该卷没有章节')
    if body.page < 0 or body.page >= len(pages):
        raise HTTPException(422, '页码超出范围')
    page = pages[body.page]
    await session.execute(
        text(
            'INSERT INTO comic_volume_covers (resource_id, volume, file_id) '
            'VALUES (:rid, :volume, :file_id) '
            'ON CONFLICT(resource_id, volume) DO UPDATE SET '
            "file_id = excluded.file_id, created_at = datetime('now')"
        ),
        {'rid': rid, 'volume': volume, 'file_id': page.file_id},
    )
    await session.commit()
    return ComicVolumeCoverOut(
        volume=volume, page=page.index, file_id=page.file_id, explicit=True
    )


@router.delete('/resources/{rid}/comic/volume-covers/{volume}', status_code=204)
async def delete_comic_volume_cover(
    rid: int,
    volume: int,
    session: AsyncSession = Depends(get_session),
) -> Response:
    if volume < 1:
        raise HTTPException(422, '卷号无效')
    await _comic_row(rid, session)
    await session.execute(
        text(
            'DELETE FROM comic_volume_covers WHERE resource_id = :rid AND volume = :volume'
        ),
        {'rid': rid, 'volume': volume},
    )
    await session.commit()
    return Response(status_code=204)
