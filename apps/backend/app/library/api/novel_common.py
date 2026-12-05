"""小说接口共享：主文件解析与章节覆盖读取。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.novels import NovelBook, parse_novel


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


async def primary_novel(rid: int, session: AsyncSession) -> tuple[NovelBook, Path]:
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
    return book, path


async def chapter_overrides(
    rid: int, session: AsyncSession
) -> dict[int, tuple[str | None, str]]:
    rows = (
        await session.execute(
            text(
                'SELECT chapter_index, title, content FROM novel_chapter_edits '
                'WHERE resource_id = :rid'
            ),
            {'rid': rid},
        )
    ).all()
    return {int(index): (title, content) for index, title, content in rows}
