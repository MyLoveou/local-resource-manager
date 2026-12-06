"""小说批注：章节/段落锚定的文本批注。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.api.novel_common import now_iso
from app.shared.db.db import get_session
from app.shared.models import StrictApiModel

router = APIRouter(tags=['library'])

COLORS = {'yellow', 'green', 'blue', 'pink'}


class AnnotationIn(StrictApiModel):
    chapter_index: int = 0
    paragraph_index: int = 0
    start_offset: int = 0
    end_offset: int = 0
    text: str
    note: str = ''
    color: str = 'yellow'


class AnnotationPatch(StrictApiModel):
    note: str | None = None
    color: str | None = None


class AnnotationOut(StrictApiModel):
    id: int
    chapter_index: int
    paragraph_index: int
    start_offset: int
    end_offset: int
    text: str
    note: str
    color: str
    created_at: str


def _row(r) -> AnnotationOut:
    return AnnotationOut(
        id=r[0],
        chapter_index=r[1],
        paragraph_index=r[2],
        start_offset=r[3],
        end_offset=r[4],
        text=r[5],
        note=r[6],
        color=r[7],
        created_at=r[8],
    )


@router.get('/resources/{rid}/novel/annotations')
async def list_annotations(
    rid: int, session: AsyncSession = Depends(get_session)
) -> list[AnnotationOut]:
    rows = (
        await session.execute(
            text(
                'SELECT id, chapter_index, paragraph_index, start_offset, end_offset, '
                'text, note, color, created_at FROM novel_annotations '
                'WHERE resource_id=:rid ORDER BY chapter_index, paragraph_index, start_offset'
            ),
            {'rid': rid},
        )
    ).all()
    return [_row(row) for row in rows]


@router.post('/resources/{rid}/novel/annotations', status_code=201)
async def create_annotation(
    rid: int, body: AnnotationIn, session: AsyncSession = Depends(get_session)
) -> AnnotationOut:
    value = body.text.strip()
    if not value:
        raise HTTPException(422, '批注文本不能为空')
    if body.end_offset <= body.start_offset:
        raise HTTPException(422, '批注范围无效')
    if body.color not in COLORS:
        raise HTTPException(422, '未知批注颜色')
    exists = await session.scalar(
        text('SELECT 1 FROM resources WHERE id=:rid'), {'rid': rid}
    )
    if exists is None:
        raise HTTPException(404, '作品不存在')
    result = await session.execute(
        text(
            'INSERT INTO novel_annotations (resource_id, chapter_index, paragraph_index, '
            'start_offset, end_offset, text, note, color, created_at) '
            'VALUES (:rid, :ci, :pi, :start, :end, :text, :note, :color, :now)'
        ),
        {
            'rid': rid,
            'ci': body.chapter_index,
            'pi': body.paragraph_index,
            'start': body.start_offset,
            'end': body.end_offset,
            'text': value,
            'note': body.note.strip(),
            'color': body.color,
            'now': now_iso(),
        },
    )
    await session.commit()
    created = await session.execute(
        text(
            'SELECT id, chapter_index, paragraph_index, start_offset, end_offset, text, '
            'note, color, created_at FROM novel_annotations WHERE id=:id'
        ),
        {'id': result.lastrowid},
    )
    return _row(created.first())


@router.patch('/resources/{rid}/novel/annotations/{aid}')
async def update_annotation(
    rid: int, aid: int, body: AnnotationPatch, session: AsyncSession = Depends(get_session)
) -> AnnotationOut:
    row = (
        await session.execute(
            text('SELECT note, color FROM novel_annotations WHERE id=:aid AND resource_id=:rid'),
            {'aid': aid, 'rid': rid},
        )
    ).first()
    if row is None:
        raise HTTPException(404, '批注不存在')
    note = row[0] if body.note is None else body.note.strip()
    color = row[1] if body.color is None else body.color
    if color not in COLORS:
        raise HTTPException(422, '未知批注颜色')
    await session.execute(
        text('UPDATE novel_annotations SET note=:note, color=:color WHERE id=:aid'),
        {'note': note, 'color': color, 'aid': aid},
    )
    await session.commit()
    updated = await session.execute(
        text(
            'SELECT id, chapter_index, paragraph_index, start_offset, end_offset, text, '
            'note, color, created_at FROM novel_annotations WHERE id=:id'
        ),
        {'id': aid},
    )
    return _row(updated.first())


@router.delete('/resources/{rid}/novel/annotations/{aid}', status_code=204)
async def delete_annotation(
    rid: int, aid: int, session: AsyncSession = Depends(get_session)
) -> None:
    result = await session.execute(
        text('DELETE FROM novel_annotations WHERE id=:aid AND resource_id=:rid'),
        {'aid': aid, 'rid': rid},
    )
    await session.commit()
    if result.rowcount == 0:
        raise HTTPException(404, '批注不存在')
