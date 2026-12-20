"""漫画阅读：页列表与阅读进度。

漫画包在导入时已把每一页写成 `files`（role=page，第 0 页同时是 role=primary），
按文件 id 升序即为阅读顺序。前端只需拿到 file_id 拼内容地址，不需要把图片读进内存。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.db.db import get_session
from app.shared.models import ApiModel, StrictApiModel

router = APIRouter(tags=['library'])


class ComicPageOut(ApiModel):
    index: int
    file_id: int
    format: str
    width: int | None = None
    height: int | None = None


class ComicProgressOut(ApiModel):
    current_page: int
    total_pages: int
    completed: bool


class ComicBookmarkOut(ApiModel):
    id: int
    page: int
    note: str | None = None
    created_at: str | None = None


class ComicChapterOut(ApiModel):
    id: int
    title: str
    start_page: int
    end_page: int
    volume: int | None = None


class ComicVolumeCoverOut(ApiModel):
    volume: int
    page: int
    file_id: int
    explicit: bool


class ComicBookOut(ApiModel):
    resource_id: int
    title: str
    pages: list[ComicPageOut]
    progress: ComicProgressOut
    bookmarks: list[ComicBookmarkOut] = Field(default_factory=list)
    chapters: list[ComicChapterOut] = Field(default_factory=list)
    volume_covers: list[ComicVolumeCoverOut] = Field(default_factory=list)


class ComicProgressIn(StrictApiModel):
    page: int


class ComicBookmarkIn(StrictApiModel):
    page: int
    note: str | None = None


class ComicChapterIn(StrictApiModel):
    title: str = Field(min_length=1, max_length=120)
    start_page: int = Field(ge=0)
    end_page: int = Field(ge=0)
    volume: int | None = Field(default=None, ge=1)


async def _comic_row(rid: int, session: AsyncSession):
    row = (
        await session.execute(
            text(
                'SELECT r.id, r.title, r.type FROM resources r '
                "WHERE r.id = :rid AND r.status = 'active' LIMIT 1"
            ),
            {'rid': rid},
        )
    ).first()
    if row is None:
        raise HTTPException(404, '漫画不存在')
    if row.type != 'comic':
        raise HTTPException(422, '该资源不是漫画')
    return row


async def _pages(rid: int, session: AsyncSession) -> list[ComicPageOut]:
    rows = (
        await session.execute(
            text(
                'SELECT id, format, width, height FROM files '
                "WHERE resource_id = :rid AND role IN ('primary', 'page') "
                'ORDER BY id'
            ),
            {'rid': rid},
        )
    ).all()
    pages: list[ComicPageOut] = []
    for index, row in enumerate(rows):
        pages.append(
            ComicPageOut(
                index=index,
                file_id=int(row.id),
                format=(row.format or '').lower(),
                width=row.width,
                height=row.height,
            )
        )
    return pages


def _progress_out(current: int, total: int, completed: bool) -> ComicProgressOut:
    return ComicProgressOut(
        current_page=current,
        total_pages=total,
        completed=completed or (total > 0 and current >= total - 1),
    )


async def _bookmarks(rid: int, session: AsyncSession) -> list[ComicBookmarkOut]:
    rows = (
        await session.execute(
            text(
                'SELECT id, page, note, created_at FROM comic_bookmarks '
                'WHERE resource_id = :rid ORDER BY page'
            ),
            {'rid': rid},
        )
    ).all()
    return [
        ComicBookmarkOut(
            id=int(row.id),
            page=int(row.page),
            note=row.note,
            created_at=row.created_at,
        )
        for row in rows
    ]


async def _chapters(rid: int, session: AsyncSession) -> list[ComicChapterOut]:
    rows = (
        await session.execute(
            text(
                'SELECT id, title, start_page, end_page, volume FROM comic_chapters '
                'WHERE resource_id = :rid ORDER BY COALESCE(volume, 0), start_page'
            ),
            {'rid': rid},
        )
    ).all()
    return [
        ComicChapterOut(
            id=int(row.id),
            title=row.title,
            start_page=int(row.start_page),
            end_page=int(row.end_page),
            volume=int(row.volume) if row.volume is not None else None,
        )
        for row in rows
    ]


async def _volume_covers(
    rid: int, pages: list[ComicPageOut], session: AsyncSession
) -> list[ComicVolumeCoverOut]:
    """卷封面：显式选择优先（file 仍属于本漫画页），否则取该卷首章起始页。"""
    if not pages:
        return []
    rows = (
        await session.execute(
            text(
                'SELECT volume, start_page FROM comic_chapters '
                'WHERE resource_id = :rid AND volume IS NOT NULL ORDER BY volume, start_page'
            ),
            {'rid': rid},
        )
    ).all()
    first_pages: dict[int, int] = {}
    for row in rows:
        volume = int(row.volume)
        if volume not in first_pages:
            first_pages[volume] = int(row.start_page)
    if not first_pages:
        return []
    explicit_rows = (
        await session.execute(
            text('SELECT volume, file_id FROM comic_volume_covers WHERE resource_id = :rid'),
            {'rid': rid},
        )
    ).all()
    explicit = {int(row.volume): int(row.file_id) for row in explicit_rows}
    page_by_file = {page.file_id: page for page in pages}
    covers: list[ComicVolumeCoverOut] = []
    for volume in sorted(first_pages):
        chosen = page_by_file.get(explicit.get(volume, -1))
        if chosen is not None:
            covers.append(
                ComicVolumeCoverOut(
                    volume=volume, page=chosen.index, file_id=chosen.file_id, explicit=True
                )
            )
            continue
        page = pages[min(max(first_pages[volume], 0), len(pages) - 1)]
        covers.append(
            ComicVolumeCoverOut(
                volume=volume, page=page.index, file_id=page.file_id, explicit=False
            )
        )
    return covers


async def read_comic(rid: int, session: AsyncSession) -> ComicBookOut:
    row = await _comic_row(rid, session)
    pages = await _pages(rid, session)
    if not pages:
        raise HTTPException(404, '漫画没有可阅读的页面')
    saved = (
        await session.execute(
            text('SELECT current_page, completed FROM comic_progress WHERE resource_id = :rid'),
            {'rid': rid},
        )
    ).first()
    current = 0
    completed = False
    if saved is not None:
        current = min(max(int(saved.current_page), 0), len(pages) - 1)
        completed = bool(saved.completed)
    chapters = await _chapters(rid, session)
    return ComicBookOut(
        resource_id=rid,
        title=row.title,
        pages=pages,
        progress=_progress_out(current, len(pages), completed),
        bookmarks=await _bookmarks(rid, session),
        chapters=chapters,
        volume_covers=await _volume_covers(rid, pages, session),
    )


@router.get('/resources/{rid}/comic')
async def get_comic(rid: int, session: AsyncSession = Depends(get_session)):
    return await read_comic(rid, session)


@router.put('/resources/{rid}/comic/progress')
async def put_comic_progress(
    rid: int,
    body: ComicProgressIn,
    session: AsyncSession = Depends(get_session),
):
    await _comic_row(rid, session)
    pages = await _pages(rid, session)
    if not pages:
        raise HTTPException(404, '漫画没有可阅读的页面')
    if body.page < 0 or body.page >= len(pages):
        raise HTTPException(422, '页码超出范围')
    completed = body.page >= len(pages) - 1
    await session.execute(
        text(
            'INSERT INTO comic_progress (resource_id, current_page, total_pages, completed, updated_at) '
            "VALUES (:rid, :page, :total, :completed, datetime('now')) "
            'ON CONFLICT(resource_id) DO UPDATE SET '
            'current_page = excluded.current_page, total_pages = excluded.total_pages, '
            "completed = excluded.completed, updated_at = datetime('now')"
        ),
        {'rid': rid, 'page': body.page, 'total': len(pages), 'completed': int(completed)},
    )
    await session.commit()
    return _progress_out(body.page, len(pages), completed)


@router.delete('/resources/{rid}/comic/progress', status_code=204)
async def delete_comic_progress(
    rid: int,
    session: AsyncSession = Depends(get_session),
) -> Response:
    await session.execute(
        text('DELETE FROM comic_progress WHERE resource_id = :rid'),
        {'rid': rid},
    )
    await session.commit()
    return Response(status_code=204)


@router.get('/resources/{rid}/comic/bookmarks', response_model=list[ComicBookmarkOut])
async def list_comic_bookmarks(rid: int, session: AsyncSession = Depends(get_session)):
    await _comic_row(rid, session)
    return await _bookmarks(rid, session)


@router.post('/resources/{rid}/comic/bookmarks', response_model=ComicBookmarkOut)
async def upsert_comic_bookmark(
    rid: int,
    body: ComicBookmarkIn,
    session: AsyncSession = Depends(get_session),
):
    await _comic_row(rid, session)
    pages = await _pages(rid, session)
    if not pages:
        raise HTTPException(404, '漫画没有可阅读的页面')
    if body.page < 0 or body.page >= len(pages):
        raise HTTPException(422, '页码超出范围')
    note_provided = 'note' in body.model_fields_set
    note = (body.note or '').strip()[:200] or None
    await session.execute(
        text(
            'INSERT INTO comic_bookmarks (resource_id, page, note) '
            'VALUES (:rid, :page, :note) '
            'ON CONFLICT(resource_id, page) DO UPDATE SET note = '
            'CASE WHEN :note_provided THEN excluded.note ELSE comic_bookmarks.note END'
        ),
        {'rid': rid, 'page': body.page, 'note': note, 'note_provided': int(note_provided)},
    )
    await session.commit()
    row = (
        await session.execute(
            text(
                'SELECT id, page, note, created_at FROM comic_bookmarks '
                'WHERE resource_id = :rid AND page = :page'
            ),
            {'rid': rid, 'page': body.page},
        )
    ).first()
    assert row is not None
    return ComicBookmarkOut(
        id=int(row.id),
        page=int(row.page),
        note=row.note,
        created_at=row.created_at,
    )


@router.get('/resources/{rid}/comic/chapters', response_model=list[ComicChapterOut])
async def list_comic_chapters(rid: int, session: AsyncSession = Depends(get_session)):
    await _comic_row(rid, session)
    return await _chapters(rid, session)


@router.post('/resources/{rid}/comic/chapters', response_model=ComicChapterOut)
async def create_comic_chapter(
    rid: int,
    body: ComicChapterIn,
    session: AsyncSession = Depends(get_session),
):
    await _comic_row(rid, session)
    pages = await _pages(rid, session)
    if not pages:
        raise HTTPException(404, '漫画没有可阅读的页面')
    if body.start_page > body.end_page:
        raise HTTPException(422, '章节起始页不能大于结束页')
    if body.end_page >= len(pages):
        raise HTTPException(422, '章节页码超出范围')
    title = body.title.strip()
    if not title:
        raise HTTPException(422, '章节标题不能为空')
    overlap = await session.scalar(
        text(
            'SELECT 1 FROM comic_chapters WHERE resource_id = :rid '
            'AND NOT (end_page < :start OR start_page > :end) LIMIT 1'
        ),
        {'rid': rid, 'start': body.start_page, 'end': body.end_page},
    )
    if overlap:
        raise HTTPException(422, '章节范围重叠')
    result = await session.execute(
        text(
            'INSERT INTO comic_chapters (resource_id, title, start_page, end_page, volume) '
            'VALUES (:rid, :title, :start, :end, :volume)'
        ),
        {
            'rid': rid,
            'title': title,
            'start': body.start_page,
            'end': body.end_page,
            'volume': body.volume,
        },
    )
    chapter_id = int(result.lastrowid)
    await session.commit()
    return ComicChapterOut(
        id=chapter_id,
        title=title,
        start_page=body.start_page,
        end_page=body.end_page,
        volume=body.volume,
    )


@router.delete('/resources/{rid}/comic/chapters/{chapter_id}', status_code=204)
async def delete_comic_chapter(
    rid: int,
    chapter_id: int,
    session: AsyncSession = Depends(get_session),
) -> Response:
    await _comic_row(rid, session)
    result = await session.execute(
        text('DELETE FROM comic_chapters WHERE id = :id AND resource_id = :rid'),
        {'id': chapter_id, 'rid': rid},
    )
    if result.rowcount == 0:
        raise HTTPException(404, '章节不存在')
    await session.commit()
    return Response(status_code=204)


@router.delete('/resources/{rid}/comic/bookmarks/{bookmark_id}', status_code=204)
async def delete_comic_bookmark(
    rid: int,
    bookmark_id: int,
    session: AsyncSession = Depends(get_session),
) -> Response:
    await _comic_row(rid, session)
    result = await session.execute(
        text('DELETE FROM comic_bookmarks WHERE id = :id AND resource_id = :rid'),
        {'id': bookmark_id, 'rid': rid},
    )
    if result.rowcount == 0:
        raise HTTPException(404, '书签不存在')
    await session.commit()
    return Response(status_code=204)
