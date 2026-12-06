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


class ComicBookOut(ApiModel):
    resource_id: int
    title: str
    pages: list[ComicPageOut]
    progress: ComicProgressOut
    bookmarks: list[ComicBookmarkOut] = Field(default_factory=list)


class ComicProgressIn(StrictApiModel):
    page: int


class ComicBookmarkIn(StrictApiModel):
    page: int
    note: str | None = None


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
    return ComicBookOut(
        resource_id=rid,
        title=row.title,
        pages=pages,
        progress=_progress_out(current, len(pages), completed),
        bookmarks=await _bookmarks(rid, session),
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
    note = (body.note or '').strip()[:200] or None
    await session.execute(
        text(
            'INSERT INTO comic_bookmarks (resource_id, page, note) '
            'VALUES (:rid, :page, :note) '
            'ON CONFLICT(resource_id, page) DO UPDATE SET note = excluded.note'
        ),
        {'rid': rid, 'page': body.page, 'note': note},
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
