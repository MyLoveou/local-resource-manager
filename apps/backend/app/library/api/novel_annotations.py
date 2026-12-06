"""Page notes for PDF novels (the PDF itself is not modified)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.db.db import get_session
from app.shared.models import ApiModel, StrictApiModel

router = APIRouter(tags=['library'])


class PdfAnnotationOut(ApiModel):
    id: int
    page: int
    note: str
    created_at: str | None = None


class PdfAnnotationIn(StrictApiModel):
    page: int = Field(ge=1)
    note: str = Field(min_length=1, max_length=2000)


async def _pdf_resource(rid: int, session: AsyncSession) -> None:
    row = (
        await session.execute(
            text(
                'SELECT r.type, f.path FROM resources r '
                "JOIN files f ON f.resource_id = r.id AND f.role = 'primary' "
                "WHERE r.id = :rid AND r.status = 'active' LIMIT 1"
            ),
            {'rid': rid},
        )
    ).first()
    if row is None:
        raise HTTPException(404, '小说不存在或没有主文件')
    if row.type != 'novel' or not str(row.path).lower().endswith('.pdf'):
        raise HTTPException(422, '该资源不是 PDF 小说')


async def _list(rid: int, session: AsyncSession) -> list[PdfAnnotationOut]:
    rows = (
        await session.execute(
            text(
                'SELECT id, page, note, created_at FROM pdf_annotations '
                'WHERE resource_id = :rid ORDER BY page, id'
            ),
            {'rid': rid},
        )
    ).all()
    return [
        PdfAnnotationOut(id=int(row.id), page=int(row.page), note=row.note, created_at=row.created_at)
        for row in rows
    ]


@router.get('/resources/{rid}/pdf-annotations', response_model=list[PdfAnnotationOut])
async def list_pdf_annotations(rid: int, session: AsyncSession = Depends(get_session)):
    await _pdf_resource(rid, session)
    return await _list(rid, session)


@router.post('/resources/{rid}/pdf-annotations', response_model=PdfAnnotationOut)
async def create_pdf_annotation(
    rid: int,
    body: PdfAnnotationIn,
    session: AsyncSession = Depends(get_session),
):
    await _pdf_resource(rid, session)
    note = body.note.strip()
    if not note:
        raise HTTPException(422, '批注内容不能为空')
    result = await session.execute(
        text('INSERT INTO pdf_annotations (resource_id, page, note) VALUES (:rid, :page, :note)'),
        {'rid': rid, 'page': body.page, 'note': note},
    )
    await session.commit()
    annotation_id = int(result.lastrowid)
    row = (
        await session.execute(
            text('SELECT id, page, note, created_at FROM pdf_annotations WHERE id = :id'),
            {'id': annotation_id},
        )
    ).first()
    return PdfAnnotationOut(
        id=int(row.id), page=int(row.page), note=row.note, created_at=row.created_at
    )


@router.delete('/resources/{rid}/pdf-annotations/{annotation_id}', status_code=204)
async def delete_pdf_annotation(
    rid: int,
    annotation_id: int,
    session: AsyncSession = Depends(get_session),
) -> Response:
    await _pdf_resource(rid, session)
    result = await session.execute(
        text('DELETE FROM pdf_annotations WHERE id = :id AND resource_id = :rid'),
        {'id': annotation_id, 'rid': rid},
    )
    if result.rowcount == 0:
        raise HTTPException(404, '批注不存在')
    await session.commit()
    return Response(status_code=204)
