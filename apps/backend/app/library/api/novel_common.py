"""小说接口共享：主文件解析与章节覆盖读取。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.novels import NeedsOcr, NovelBook, parse_novel
from app.shared.runtime_paths import resolve_library_path


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


async def primary_novel(
    rid: int, session: AsyncSession, *, allow_ocr: bool = False
) -> tuple[NovelBook, Path]:
    """解析主文件。

    默认不在请求线程做 OCR：扫描版 PDF 抛 NeedsOcr，由阅读接口改成排队后台任务。
    """
    row = (
        await session.execute(
            text(
                "SELECT r.type, f.path, f.sha256 FROM resources r "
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
    path = resolve_library_path(row.path)
    if not path.is_file():
        raise HTTPException(404, '小说文件不存在')
    try:
        book = await asyncio.to_thread(parse_novel, path, allow_ocr=allow_ocr)
    except NeedsOcr as exc:
        exc.sha256 = str(row.sha256 or '')
        raise
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return book, path


async def editable_novel(rid: int, session: AsyncSession) -> tuple[NovelBook, Path]:
    """章节编辑/规则预览用：扫描版 PDF 未识别时给 409 而不是 500。"""
    try:
        return await primary_novel(rid, session)
    except NeedsOcr as exc:
        raise HTTPException(
            409, '扫描版 PDF 尚未完成文字识别，请先在阅读器里触发识别'
        ) from exc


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
