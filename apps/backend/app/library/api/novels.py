"""小说阅读：目录读取、本章改写与编辑审计。"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.api.novel_common import chapter_overrides, primary_novel
from app.library.api.novel_rules import apply_rules, load_rules, record_hits
from app.shared.db.db import get_session
from app.shared.media_auth import sign_media_path
from app.shared.models import ApiModel

router = APIRouter(tags=['library'])

CONTENT_TYPES = {
    'pdf': 'application/pdf',
    'epub': 'application/epub+zip',
}


class NovelChapterOut(ApiModel):
    index: int
    title: str
    content: str


class NovelBookOut(ApiModel):
    resource_id: int
    title: str
    author: str | None = None
    format: str
    content_url: str | None = None
    content_type: str | None = None
    chapters: list[NovelChapterOut]


class NovelChapterUpdate(ApiModel):
    content: str = Field(min_length=1)
    title: str | None = None


class NovelEditLogOut(ApiModel):
    id: int
    chapter_index: int
    action: str
    detail: str | None = None
    created_at: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def _read_clean_book(rid: int, session: AsyncSession) -> tuple[object, object, list]:
    book, path = await primary_novel(rid, session)
    rules = await load_rules(session)
    cleaned, hits, _ = apply_rules(book.chapters, rules)
    await record_hits(rid, hits, session)
    return book, path, cleaned


async def _apply_chapter_edits(chapters: list, rid: int, session: AsyncSession) -> list[NovelChapterOut]:
    edits = await chapter_overrides(rid, session)
    out: list[NovelChapterOut] = []
    for index, chapter in enumerate(chapters):
        title, content = edits.get(index, (None, None))
        out.append(
            NovelChapterOut(
                index=index,
                title=title or chapter.title,
                content=content if content is not None else chapter.content,
            )
        )
    return out


async def read_novel(rid: int, session: AsyncSession) -> NovelBookOut:
    book, path, cleaned = await _read_clean_book(rid, session)
    chapters = await _apply_chapter_edits(cleaned, rid, session)
    suffix = path.suffix.lower().lstrip('.')
    return NovelBookOut(
        resource_id=rid,
        title=book.title,
        author=book.author,
        format=suffix,
        content_url=sign_media_path(f'/library/resources/{rid}/content'),
        content_type=CONTENT_TYPES.get(suffix),
        chapters=chapters,
    )


@router.get('/resources/{rid}/novel')
async def get_novel(rid: int, session: AsyncSession = Depends(get_session)):
    return await read_novel(rid, session)


@router.put('/resources/{rid}/novel/chapters/{index}')
async def save_chapter(
    rid: int,
    index: int,
    body: NovelChapterUpdate,
    session: AsyncSession = Depends(get_session),
) -> NovelChapterOut:
    book, _ = await primary_novel(rid, session)
    if index < 0 or index >= len(book.chapters):
        raise HTTPException(404, '章节不存在')
    title = (body.title or '').strip() or book.chapters[index].title
    await session.execute(
        text(
            'INSERT INTO novel_chapter_edits(resource_id,chapter_index,title,content,updated_at) '
            'VALUES (:rid,:index,:title,:content,:updated) '
            'ON CONFLICT(resource_id,chapter_index) DO UPDATE SET '
            'title=excluded.title,content=excluded.content,updated_at=excluded.updated_at'
        ),
        {
            'rid': rid,
            'index': index,
            'title': title,
            'content': body.content,
            'updated': _now(),
        },
    )
    await session.execute(
        text(
            'INSERT INTO novel_edit_log(resource_id,chapter_index,action,detail,created_at) '
            "VALUES (:rid,:index,'save',:detail,:when)"
        ),
        {'rid': rid, 'index': index, 'detail': f'{len(body.content)} chars', 'when': _now()},
    )
    await session.commit()
    return NovelChapterOut(index=index, title=title, content=body.content)


@router.delete('/resources/{rid}/novel/chapters/{index}')
async def reset_chapter(
    rid: int, index: int, session: AsyncSession = Depends(get_session)
) -> NovelChapterOut:
    book, _ = await primary_novel(rid, session)
    if index < 0 or index >= len(book.chapters):
        raise HTTPException(404, '章节不存在')
    await session.execute(
        text('DELETE FROM novel_chapter_edits WHERE resource_id = :rid AND chapter_index = :index'),
        {'rid': rid, 'index': index},
    )
    await session.execute(
        text(
            'INSERT INTO novel_edit_log(resource_id,chapter_index,action,detail,created_at) '
            "VALUES (:rid,:index,'reset',NULL,:when)"
        ),
        {'rid': rid, 'index': index, 'when': _now()},
    )
    await session.commit()
    chapter = book.chapters[index]
    return NovelChapterOut(index=index, title=chapter.title, content=chapter.content)


@router.get('/resources/{rid}/novel/history')
async def novel_history(
    rid: int, limit: int = 30, session: AsyncSession = Depends(get_session)
) -> list[NovelEditLogOut]:
    rows = (
        await session.execute(
            text(
                'SELECT id, chapter_index, action, detail, created_at FROM novel_edit_log '
                'WHERE resource_id = :rid ORDER BY id DESC LIMIT :limit'
            ),
            {'rid': rid, 'limit': max(1, min(limit, 100))},
        )
    ).all()
    return [
        NovelEditLogOut(
            id=int(row.id),
            chapter_index=int(row.chapter_index),
            action=row.action,
            detail=row.detail,
            created_at=row.created_at,
        )
        for row in rows
    ]
