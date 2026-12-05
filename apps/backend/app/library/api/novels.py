"""小说阅读：解析主文件为目录/章节，供阅读页按章跳转。"""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.novels import parse_novel
from app.shared.db.db import get_session
from app.shared.models import ApiModel

router = APIRouter(tags=['library'])


class NovelChapterOut(ApiModel):
    index: int
    title: str
    content: str


class NovelBookOut(ApiModel):
    resource_id: int
    title: str
    author: str | None = None
    format: str
    chapters: list[NovelChapterOut]


async def read_novel(rid: int, session: AsyncSession) -> NovelBookOut:
    row = (
        await session.execute(
            text(
                "SELECT r.type, f.path FROM resources r "
                "JOIN files f ON f.resource_id = r.id AND f.role = 'primary' "
                "WHERE r.id = :rid AND r.status = 'active' LIMIT 1"
            ),
            {'rid': rid},
        )
    ).first()
    if row is None:
        raise HTTPException(404, '小说不存在或没有主文件')
    if row.type != 'novel':
        raise HTTPException(422, '该资源不是小说')
    path = Path(row.path)
    if not path.is_file():
        raise HTTPException(404, '小说文件不存在')
    try:
        book = await asyncio.to_thread(parse_novel, path)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return NovelBookOut(
        resource_id=rid,
        title=book.title,
        author=book.author,
        format=book.format,
        chapters=[
            NovelChapterOut(index=index, title=chapter.title, content=chapter.content)
            for index, chapter in enumerate(book.chapters)
        ],
    )


@router.get('/resources/{rid}/novel')
async def get_novel(rid: int, session: AsyncSession = Depends(get_session)):
    return await read_novel(rid, session)
