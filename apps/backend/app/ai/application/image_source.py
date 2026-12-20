"""Select image inputs and compare file revisions without re-reading media bytes."""

import asyncio
import hashlib
import json
import os
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.runtime_paths import resolve_library_path

VECTOR_PROCESSOR = "image-index-v1"
OCR_PROCESSOR = "image-ocr-v1"
TAGS_PROCESSOR = "image-tags-v1"


def source_revision(path: Path) -> str | None:
    try:
        stat = path.stat()
        identity = (os.path.normcase(str(path)), stat.st_size, stat.st_mtime_ns, stat.st_ino)
    except OSError:
        return None
    return hashlib.sha256(json.dumps(identity, ensure_ascii=True).encode()).hexdigest()


def analysis_key(path: Path, model: str, processor: str) -> str | None:
    revision = source_revision(path)
    return f"{revision}:{model}:{processor}" if revision is not None else None


async def image_paths(
    session: AsyncSession, *, thumbnails: bool = False,
) -> list[tuple[int, Path]]:
    rows = (await session.execute(text("""
        SELECT r.id, f.path FROM resources r JOIN files f ON f.resource_id = r.id
        WHERE r.type = 'image' AND r.status = 'active'
          AND (f.role = 'primary' OR (:thumbnails AND f.role = 'thumbnail'))
        ORDER BY r.id DESC, f.role != 'primary', f.id
    """), {"thumbnails": thumbnails})).all()

    def choose() -> list[tuple[int, Path]]:
        chosen = {}
        for resource_id, raw_path in rows:
            if resource_id in chosen or not raw_path:
                continue
            path = resolve_library_path(raw_path)
            if path.is_file():
                chosen[resource_id] = path
        return list(chosen.items())

    return await asyncio.to_thread(choose)


async def pending_inputs(
    session: AsyncSession, capability: str, model: str, processor: str,
    *, paths: list[tuple[int, Path]], limit: int | None = None, retry_failed: bool = False,
) -> list[tuple[int, Path]]:
    existing = {
        row.resource_id: (row.input_key, row.attempt_key, row.status, row.has_vector)
        for row in (await session.execute(text("""
            SELECT r.resource_id, r.input_key, r.attempt_key, r.status,
                   v.resource_id IS NOT NULL AS has_vector
            FROM image_ai_results r
            LEFT JOIN ai_vectors v ON r.capability = 'vector' AND v.model_id = :model
                AND v.resource_id = r.resource_id
            WHERE r.capability = :capability
        """), {"capability": capability, "model": model})).all()
    }

    def pending() -> list[tuple[int, Path]]:
        found = []
        for resource_id, path in paths:
            key = analysis_key(path, model, processor)
            last_good, last_attempt, status, has_vector = existing.get(resource_id, (None, None, None, False))
            if key is None or (key == last_good and status != "error" and (capability != "vector" or has_vector)):
                continue
            if not retry_failed and status == "error" and last_attempt == key:
                continue
            found.append((resource_id, path))
            if limit is not None and len(found) >= limit:
                break
        return found

    return await asyncio.to_thread(pending)
