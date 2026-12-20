"""Run independently retryable image capabilities against a library resource."""

from __future__ import annotations

import asyncio
from pathlib import Path
from collections.abc import Awaitable, Callable

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.application.errors import AIServiceError
from app.ai.application.image_results import ImageCapability, record_result
from app.ai.application import image_work
from app.ai.application.image_index import encode_labels, index_image_batches
from app.ai.application.image_source import (
    OCR_PROCESSOR, TAGS_PROCESSOR, VECTOR_PROCESSOR, analysis_key, image_paths, pending_inputs,
)
from app.ai.application.jobs import Job, jobs
from app.ai.application.labels import PROMPTS, select_labels
from app.ai.infrastructure import anime_tagger, image_ocr
from app.ai.infrastructure.caption_provider import DESCRIPTION_PROMPT_VERSION, caption_provider
from app.ai.infrastructure.model_store import MODEL_ID, is_installed
from app.ai.infrastructure.runtime import runtime
from app.shared.db.db import get_session_factory
from app.shared.log import logger
from app.shared.runtime_paths import resolve_library_path

_queue_lock = asyncio.Lock()


async def image_path(session: AsyncSession, resource_id: int) -> Path | None:
    rows = (await session.execute(text('''SELECT f.path FROM resources r
        LEFT JOIN files f ON f.resource_id = r.id AND f.role = 'primary'
        WHERE r.id = :id AND r.type = 'image' AND r.status = 'active'
        ORDER BY f.id'''), {'id': resource_id})).all()
    if not rows:
        raise AIServiceError('图片资源不存在', 404)
    for row in rows:
        if not row.path:
            continue
        path = resolve_library_path(row.path)
        if path.is_file():
            return path
    return None


async def pending_ocr(session: AsyncSession, limit: int = 6) -> list[int]:
    paths = await image_paths(session)
    pending = await pending_inputs(session, 'ocr', image_ocr.MODEL_ID, OCR_PROCESSOR, paths=paths, limit=limit)
    return [resource_id for resource_id, _ in pending]


async def has_pending_vectors(session: AsyncSession) -> bool:
    paths = await image_paths(session, thumbnails=True)
    return bool(await pending_inputs(session, 'vector', MODEL_ID, VECTOR_PROCESSOR, paths=paths, limit=1))


def _verify_input(path: Path, model: str, processor: str, key: str | None) -> None:
    if key is None or key != analysis_key(path, model, processor):
        raise ValueError("图片在识别过程中发生变化")


async def _ocr(session: AsyncSession, job: Job, resource_id: int, path: Path) -> None:
    key = analysis_key(path, image_ocr.MODEL_ID, OCR_PROCESSOR)
    lines = await asyncio.to_thread(image_ocr.recognize, path)
    _verify_input(path, image_ocr.MODEL_ID, OCR_PROCESSOR, key)
    await record_result(
        session, resource_id, 'ocr', image_ocr.MODEL_ID,
        result={'lines': lines}, searchable_text='\n'.join(line['text'] for line in lines), input_key=key,
    )


async def _caption(session: AsyncSession, job: Job, resource_id: int, path: Path) -> None:
    model = caption_provider.model
    key = analysis_key(path, model, DESCRIPTION_PROMPT_VERSION)
    doc = await caption_provider.analyze(path, description_only=True)
    _verify_input(path, doc.model_id, DESCRIPTION_PROMPT_VERSION, key)
    await record_result(
        session, resource_id, 'caption', doc.model_id,
        result={'caption': doc.caption, 'prompt_version': doc.prompt_version},
        searchable_text=doc.caption, input_key=key,
    )


def _require_clip() -> None:
    if not is_installed() or not runtime.dependency_ready():
        raise ValueError('请在 AI 中心安装图片索引模型')


async def _vector(session: AsyncSession, job: Job, resource_id: int, path: Path) -> None:
    _require_clip()
    await index_image_batches(
        session, job, [(resource_id, path)], await encode_labels(), set(),
        commit_batches=False, publish_progress=False,
    )


async def _tags(session: AsyncSession, job: Job, resource_id: int, path: Path) -> None:
    if anime_tagger.is_installed():
        model_id = anime_tagger.MODEL_ID
        key = analysis_key(path, model_id, TAGS_PROCESSOR)
        tags = (await asyncio.to_thread(anime_tagger.anime_tagger.analyze, path)).tags
    else:
        _require_clip()
        model_id = MODEL_ID
        key = analysis_key(path, model_id, TAGS_PROCESSOR)
        vector = (await asyncio.to_thread(runtime.encode_images, [path]))[0]
        if vector is None:
            raise ValueError('模型无法读取这张图片')
        labels = await encode_labels()
        tags = [spec.label for spec, _ in select_labels((labels @ vector).tolist())]
    _verify_input(path, model_id, TAGS_PROCESSOR, key)
    await record_result(
        session, resource_id, 'tags', model_id,
        result={'tags': tags}, searchable_text='\n'.join(tags), input_key=key,
    )


_HANDLERS: dict[ImageCapability, Callable[[AsyncSession, Job, int, Path], Awaitable[None]]] = {
    'ocr': _ocr, 'caption': _caption, 'vector': _vector, 'tags': _tags,
}


async def _run_one(session: AsyncSession, job: Job, resource_id: int, capability: ImageCapability) -> None:
    input_key = None
    try:
        path = await image_path(session, resource_id)
        if path is None:
            raise ValueError('图片原文件不可用')
        if capability == 'ocr':
            input_key = analysis_key(path, image_ocr.MODEL_ID, OCR_PROCESSOR)
        elif capability == 'vector':
            input_key = analysis_key(path, MODEL_ID, VECTOR_PROCESSOR)
        await _HANDLERS[capability](session, job, resource_id, path)
    except Exception as exc:
        await session.rollback()
        if isinstance(exc, AIServiceError) and exc.status_code == 404:
            return
        logger.warning('image capability failed resource=%s capability=%s', resource_id, capability, exc_info=True)
        await record_result(session, resource_id, capability, None,
                            error=str(exc) or type(exc).__name__, input_key=input_key)
        jobs.update(job, failed=job.failed + 1)


def _start_image_run(job: Job, capability: ImageCapability) -> None:
    async def run(current: Job) -> None:
        factory = get_session_factory()
        async with factory() as session:
            pending = await image_work.pending_items(session, current.id)
        for resource_id in pending:
            failed_before = current.failed
            async with factory() as session:
                await _run_one(session, current, resource_id, capability)
                await image_work.complete(session, current.id, resource_id, failed=current.failed > failed_before)
            jobs.update(current, done=current.done + 1)
        if current.failed:
            jobs.update(current, message=f'已处理 {current.done} 项，{current.failed} 项失败')

    jobs.start(job, run)


async def queue_image_action(
    session: AsyncSession, capability: ImageCapability, resource_ids: list[int],
) -> Job:
    async with _queue_lock:
        if jobs.has_active_kind(capability) or (capability == 'vector' and jobs.has_active_kind('index')):
            raise AIServiceError('同类图片任务正在运行，请稍后重试', 409)
        resource_ids = list(dict.fromkeys(resource_ids))
        if not resource_ids:
            raise AIServiceError('没有可分析的图片', 400)
        job = jobs.create(capability, total=len(resource_ids))
        try:
            await image_work.enqueue(session, job.id, capability, resource_ids)
        except Exception:
            jobs.update(job, status='error', message='无法保存图片任务')
            raise
        _start_image_run(job, capability)
        return job


async def recover_image_work(session: AsyncSession) -> None:
    for row in await image_work.incomplete_runs(session):
        capability = row['capability']
        is_batch = capability == 'caption_batch'
        job = jobs.create(
            'caption' if is_batch else capability, row['total'],
            job_id=row['job_id'], done=row['done'], failed=row['failed'],
        )
        if is_batch:
            from app.ai.application.service import AIService

            jobs.start(job, AIService(session).run_caption_batch)
        else:
            _start_image_run(job, capability)
