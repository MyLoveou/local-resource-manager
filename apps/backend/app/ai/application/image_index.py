"""Compute and persist image index features independently of search and orchestration."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.application.image_results import record_result
from app.ai.application.image_source import VECTOR_PROCESSOR, analysis_key
from app.ai.application.index_versions import ACTIVE, STAGE
from app.ai.application.jobs import Job, jobs
from app.ai.application.labels import PROMPTS, select_labels
from app.ai.infrastructure.image_hash import dhash_many
from app.ai.infrastructure.model_store import MODEL_ID
from app.ai.infrastructure.person_detector import person_detector
from app.ai.infrastructure.runtime import runtime

INDEX_BATCH_SIZE = 8


async def encode_labels():
    return await asyncio.to_thread(runtime.encode_text, list(PROMPTS))


def _orientation(width: int, height: int) -> str:
    if width >= height * 1.05:
        return "landscape"
    if height >= width * 1.05:
        return "portrait"
    return "square"

async def _save_attribute(
    session: AsyncSession,
    resource_id: int,
    feature: str,
    value: object,
    *,
    value_num: float | None = None,
    value_text: str | None = None,
    confidence: float | None = None,
    model: str | None = None,
    table: str,
) -> None:
    await session.execute(
        text(
            f"INSERT INTO {table} "
            "(resource_id, feature, value_json, value_num, value_text, confidence, model, updated_at) "
            "VALUES (:resource_id, :feature, :value_json, :value_num, :value_text, :confidence, :model, datetime('now')) "
            "ON CONFLICT(resource_id, feature) DO UPDATE SET "
            "value_json = excluded.value_json, value_num = excluded.value_num, "
            "value_text = excluded.value_text, confidence = excluded.confidence, "
            "model = excluded.model, updated_at = datetime('now')"
        ),
        {
            "resource_id": resource_id,
            "feature": feature,
            "value_json": json.dumps(value, ensure_ascii=False),
            "value_num": value_num,
            "value_text": value_text,
            "confidence": confidence,
            "model": model,
        },
    )

async def index_image_batches(
    session: AsyncSession,
    job: Job,
    images: list[tuple[int, Path]],
    label_vectors,
    processed: set[int],
    *,
    commit_batches: bool = True,
    publish_progress: bool = True,
    stage: bool = False,
) -> None:
    tables = STAGE if stage else ACTIVE
    for offset in range(0, len(images), INDEX_BATCH_SIZE):
        batch = images[offset : offset + INDEX_BATCH_SIZE]
        paths = [path for _resource_id, path in batch]
        keys = await asyncio.to_thread(lambda: [analysis_key(path, MODEL_ID, VECTOR_PROCESSOR) for path in paths])
        vectors = await asyncio.to_thread(runtime.encode_images, paths)
        detections = await asyncio.to_thread(person_detector.count_many, paths)
        hashes = await asyncio.to_thread(dhash_many, paths)
        for (resource_id, path), vector, detection, digest, key in zip(
            batch, vectors, detections, hashes, keys, strict=True
        ):
            if key is None or key != analysis_key(path, MODEL_ID, VECTOR_PROCESSOR):
                if not stage:
                    await record_result(session, resource_id, 'vector', MODEL_ID,
                                        error='图片在生成索引时发生变化', input_key=key)
                jobs.update(job, failed=job.failed + 1)
                processed.add(resource_id)
                continue
            if digest is not None:
                await session.execute(
                    text(
                        f"INSERT INTO {tables.hashes} (resource_id, dhash, updated_at) "
                        "VALUES (:resource_id, :dhash, datetime('now')) "
                        "ON CONFLICT(resource_id) DO UPDATE SET "
                        "dhash = excluded.dhash, updated_at = datetime('now')"
                    ),
                    {"resource_id": resource_id, "dhash": digest},
                )
            if vector is not None:
                await session.execute(
                    text(
                        f"INSERT INTO {tables.vectors} "
                        "(resource_id, model_id, dim, vector, source_path, updated_at, input_key) "
                        "VALUES (:resource_id, :model, :dim, :vector, :path, datetime('now'), :input_key) "
                        "ON CONFLICT(resource_id) DO UPDATE SET "
                        "model_id = excluded.model_id, dim = excluded.dim, "
                        "vector = excluded.vector, source_path = excluded.source_path, "
                        "updated_at = datetime('now'), input_key = excluded.input_key"
                    ),
                    {
                        "resource_id": resource_id,
                        "model": MODEL_ID,
                        "dim": int(vector.shape[0]),
                        "vector": vector.astype("<f4").tobytes(),
                        "path": str(path),
                        "input_key": key,
                    },
                )
                if not stage:
                    await record_result(session, resource_id, 'vector', MODEL_ID, input_key=key)
                    await session.execute(text(
                        "DELETE FROM ai_attributes WHERE resource_id = :id "
                        "AND (feature LIKE 'label:%' OR (feature = 'caption' AND model = 'clip-label'))"
                    ), {'id': resource_id})
                label_scores = label_vectors @ vector.astype("float32")
                selected = select_labels([float(value) for value in label_scores])
                for spec, score in selected:
                    await _save_attribute(
                        session,
                        resource_id,
                        f"label:{spec.label}",
                        {"label": spec.label, "score": score},
                        value_num=score,
                        value_text=spec.label,
                        confidence=score,
                        model="clip-label",
                        table=tables.attributes,
                    )
                caption = "、".join(spec.label for spec, _score in selected)
                if caption:
                    await _save_attribute(
                        session,
                        resource_id,
                        "caption",
                        {"text": caption},
                        value_text=caption,
                        confidence=1.0,
                        model="clip-label",
                        table=tables.attributes,
                    )
            else:
                if not stage:
                    await record_result(session, resource_id, 'vector', MODEL_ID,
                                        error='模型无法读取这张图片', input_key=key)
                jobs.update(job, failed=job.failed + 1)
            if detection is not None:
                await _save_attribute(
                    session,
                    resource_id,
                    "person_count",
                    detection.count,
                    value_num=detection.count,
                    confidence=detection.confidence,
                    model="yolov8n",
                    table=tables.attributes,
                )
                orientation = _orientation(
                    detection.width, detection.height
                )
                await _save_attribute(
                    session,
                    resource_id,
                    "orientation",
                    orientation,
                    value_text=orientation,
                    confidence=1.0,
                    model="image-dimensions",
                    table=tables.attributes,
                )
            processed.add(resource_id)
        if commit_batches:
            await session.commit()
        if publish_progress:
            jobs.update(job, done=len(processed), message=f"已索引 {len(processed)}/{job.total}")
