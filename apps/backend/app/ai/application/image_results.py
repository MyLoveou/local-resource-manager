"""Per-image capability results shared by background jobs and the inspector."""

from __future__ import annotations

import json
from typing import Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.models import ApiModel

ImageCapability = Literal['ocr', 'vector', 'caption', 'tags']
CAPABILITIES: tuple[ImageCapability, ...] = ('ocr', 'vector', 'caption', 'tags')


class OCRLine(ApiModel):
    text: str
    confidence: float
    box: list[tuple[float, float]]


class ImageResult(ApiModel):
    capability: ImageCapability
    status: Literal['pending', 'ready', 'error'] = 'pending'
    model: str | None = None
    updated_at: str | None = None
    error: str | None = None
    caption: str | None = None
    prompt_version: str | None = None
    legacy_ocr: str | None = None
    lines: list[OCRLine] = []
    tags: list[str] = []


async def record_result(
    session: AsyncSession, resource_id: int, capability: ImageCapability,
    model: str | None, *, result: dict | None = None, searchable_text: str = '',
    error: str | None = None,
    input_key: str | None = None,
) -> None:
    await session.execute(
        text('''INSERT INTO image_ai_results
                (resource_id, capability, status, model_id, result_json, searchable_text, error,
                 input_key, attempt_key)
                VALUES (:id, :capability, :status, :model, :result, :searchable, :error,
                        CASE WHEN :error IS NULL THEN :input_key END, :input_key)
                ON CONFLICT(resource_id, capability) DO UPDATE SET
                  status = excluded.status,
        model_id = CASE WHEN excluded.error IS NULL THEN excluded.model_id ELSE coalesce(image_ai_results.model_id, excluded.model_id) END,
                  result_json = CASE WHEN excluded.error IS NULL THEN excluded.result_json ELSE image_ai_results.result_json END,
                  searchable_text = CASE WHEN excluded.error IS NULL THEN excluded.searchable_text ELSE image_ai_results.searchable_text END,
                  input_key = coalesce(excluded.input_key, image_ai_results.input_key),
                  attempt_key = excluded.attempt_key,
                  error = excluded.error, updated_at = datetime('now')'''),
        {'id': resource_id, 'capability': capability, 'status': 'error' if error else 'ready',
         'model': model, 'result': json.dumps(result or {}, ensure_ascii=False),
         'searchable': searchable_text, 'error': error, 'input_key': input_key},
    )


async def image_results(session: AsyncSession, resource_id: int) -> list[ImageResult]:
    rows = (await session.execute(
        text('SELECT * FROM image_ai_results WHERE resource_id = :id'), {'id': resource_id},
    )).mappings().all()
    by_kind = {
        row['capability']: ImageResult(
            capability=row['capability'], status=row['status'], model=row['model_id'],
            error=row['error'], updated_at=row['updated_at'], **json.loads(row['result_json']),
        ) for row in rows
    }
    params = {'id': resource_id}
    doc = (await session.execute(text('SELECT * FROM ai_documents WHERE resource_id = :id'), params)).mappings().first()
    if doc is not None:
        caption = by_kind.setdefault('caption', ImageResult(capability='caption', status='ready'))
        if caption.caption is None:
            caption.caption = doc['caption']
            caption.prompt_version = doc['prompt_version']
            caption.model = doc['model_id']
            caption.updated_at = caption.updated_at or doc['updated_at']
        ocr = by_kind.setdefault('ocr', ImageResult(capability='ocr'))
        if not ocr.lines and ocr.status != 'ready':
            ocr.legacy_ocr = doc['ocr_text'] or None
        by_kind.setdefault('tags', ImageResult(
            capability='tags', status='ready', model=doc['model_id'],
            updated_at=doc['updated_at'], tags=json.loads(doc['tags_json']),
        ))
    vector = (await session.execute(
        text('SELECT model_id, updated_at FROM ai_vectors WHERE resource_id = :id'), params,
    )).first()
    if vector:
        by_kind.setdefault('vector', ImageResult(
            capability='vector', status='ready', model=vector.model_id, updated_at=vector.updated_at,
        ))
    return [by_kind.get(kind) or ImageResult(capability=kind) for kind in CAPABILITIES]
