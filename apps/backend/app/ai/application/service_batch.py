"""AIService 图片分析批处理 mixin：VLM caption、失败归档与动漫标签兜底。"""
from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
from sqlalchemy import text

from app.ai.application import image_work
from app.ai.application.errors import AIServiceError
from app.ai.application.image_results import record_result
from app.ai.application.image_source import analysis_key, image_paths
from app.ai.application.jobs import Job, jobs
from app.ai.application.schemas import AIJob
from app.ai.application.service_jobs import job_schema
from app.ai.infrastructure import anime_tagger
from app.ai.infrastructure.caption_provider import PROMPT_VERSION, caption_provider
from app.shared.config import settings
from app.shared.db.db import get_session_factory
from app.shared.log import logger


class CaptionBatchMixin:
    """图片文案/标签分析任务：入队、逐图处理、失败归档与回退。"""

    async def analyze_images(
        self,
        resource_ids: list[int] | None = None,
        only_pending: bool = True,
    ) -> AIJob:
        if not await caption_provider.available():
            raise AIServiceError(
                f"尚未安装可用的 VLM 模型，请先运行：ollama pull {caption_provider.model}"
            )
        images = await image_paths(self.session)
        if resource_ids:
            selected = set(resource_ids)
            images = [(rid, path) for rid, path in images if rid in selected]
        if only_pending:
            rows = (await self.session.execute(text(
                "SELECT resource_id, input_key FROM ai_documents WHERE status = 'ready'"
            ))).all()
            stored = dict(rows)
            model = caption_provider.model
            images = await asyncio.to_thread(lambda: [
                (rid, path) for rid, path in images
                if stored.get(rid) != analysis_key(path, model, PROMPT_VERSION)
            ])
        if jobs.has_active():
            raise AIServiceError("已有 AI 任务在运行")
        job = jobs.create("caption", total=len(images))
        if not images:
            jobs.update(job, status="done", message="没有待分析图片")
            return job_schema(job)
        try:
            await image_work.enqueue(self.session, job.id, "caption_batch", [rid for rid, _ in images])
        except Exception:
            jobs.update(job, status="error", message="无法保存图片任务")
            raise
        jobs.start(job, self.run_caption_batch)
        return job_schema(job)

    async def _analysis_contexts(self, resource_ids: list[int]) -> dict[int, dict]:
        wanted = set(resource_ids)
        if not wanted:
            return {}
        params = {f"id{index}": resource_id for index, resource_id in enumerate(wanted)}
        placeholders = ", ".join(f":id{index}" for index in range(len(wanted)))
        rows = (
            await self.session.execute(
                text(
                    "SELECT rt.resource_id, t.name FROM resource_tags rt "
                    "JOIN tags t ON t.id = rt.tag_id "
                    f"WHERE rt.resource_id IN ({placeholders})"
                ),
                params,
            )
        ).all()
        tags: dict[int, list[str]] = {}
        for resource_id, name in rows:
            values = tags.setdefault(int(resource_id), [])
            if name and str(name) not in values:
                values.append(str(name))
        rows = (
            await self.session.execute(
                text(
                    "SELECT rc.resource_id, c.name FROM resource_categories rc "
                    "JOIN categories c ON c.id = rc.category_id "
                    f"WHERE rc.resource_id IN ({placeholders})"
                ),
                params,
            )
        ).all()
        categories: dict[int, list[str]] = {}
        for resource_id, name in rows:
            values = categories.setdefault(int(resource_id), [])
            if name and str(name) not in values:
                values.append(str(name))
        rows = (
            await self.session.execute(
                text(
                    "SELECT rc.resource_id, c.name FROM resource_characters rc "
                    "JOIN characters c ON c.id = rc.character_id "
                    f"WHERE rc.resource_id IN ({placeholders})"
                ),
                params,
            )
        ).all()
        characters: dict[int, list[str]] = {}
        for resource_id, name in rows:
            values = characters.setdefault(int(resource_id), [])
            if name and str(name) not in values:
                values.append(str(name))
        rows = (
            await self.session.execute(
                text(
                    "SELECT rp.resource_id, p.name FROM resource_persons rp "
                    "JOIN persons p ON p.id = rp.person_id "
                    f"WHERE rp.resource_id IN ({placeholders})"
                ),
                params,
            )
        ).all()
        persons: dict[int, list[str]] = {}
        for resource_id, name in rows:
            values = persons.setdefault(int(resource_id), [])
            if name and str(name) not in values:
                values.append(str(name))
        result: dict[int, dict] = {}
        for resource_id in wanted:
            context = {
                "categories": categories.get(resource_id, [])[:8],
                "tags": tags.get(resource_id, [])[:12],
                "characters": characters.get(resource_id, [])[:5],
                "persons": persons.get(resource_id, [])[:5],
            }
            if any(context.values()):
                result[resource_id] = context
        return result

    @staticmethod
    def _failure_kind(exc: Exception) -> str:
        if isinstance(exc, httpx.HTTPStatusError):
            body = exc.response.text.lower() if exc.response is not None else ""
            if "token repeat limit" in body:
                return "token_repeat_limit"
            return "ollama_http"
        if isinstance(exc, ValueError):
            return "invalid_json"
        if isinstance(exc, FileNotFoundError):
            return "image_missing"
        if isinstance(exc, (httpx.ConnectError, httpx.TimeoutException)):
            return "ollama_unavailable"
        return type(exc).__name__

    @staticmethod
    def _archive_failure(
        job_id: str,
        resource_id: int,
        path: Path,
        kind: str,
        detail: str,
    ) -> None:
        root = settings.db_path.parent / "ai-failures" / job_id
        root.mkdir(parents=True, exist_ok=True)
        try:
            from PIL import Image, ImageOps

            with Image.open(path) as opened:
                image = ImageOps.exif_transpose(opened).convert("RGB")
                image.thumbnail((320, 320), Image.Resampling.LANCZOS)
                image.save(root / f"{resource_id}.jpg", format="JPEG", quality=82)
        except Exception:
            pass
        (root / f"{resource_id}-error.txt").write_text(
            f"{kind}\n{detail}", encoding="utf-8"
        )
        manifest = root / "manifest.json"
        try:
            entries = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            entries = []
        entries.append(
            {
                "resource_id": resource_id,
                "path": str(path),
                "kind": kind,
                "error": detail[:4000],
                "at": datetime.now(UTC).isoformat(timespec="seconds"),
            }
        )
        manifest.write_text(
            json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    async def run_caption_batch(self, job: Job) -> None:
        from app.ai.application.service import AIService

        factory = get_session_factory()
        async with factory() as session:
            service = AIService(session)
            pending = await image_work.pending_items(session, job.id)
            paths = dict(await image_paths(session))
            images = [(rid, paths[rid]) for rid in pending if rid in paths]
            for rid in pending:
                if rid not in paths:
                    await image_work.complete(session, job.id, rid, failed=True)
                    jobs.update(job, done=job.done + 1, failed=job.failed + 1)
            model = caption_provider.model
            keys = await asyncio.to_thread(lambda: {
                rid: analysis_key(path, model, PROMPT_VERSION) for rid, path in images
            })
            jobs.update(job, message="准备分析文案" if images else "没有待分析图片")
            contexts = await service._analysis_contexts([rid for rid, _ in images])
            concurrency = await service.effective_concurrency()
            logger.info(
                "AI caption job %s concurrency=%s", job.id, concurrency
            )
            semaphore = asyncio.Semaphore(max(1, concurrency))

            async def analyze_one(resource_id: int, path: Path):
                async with semaphore:
                    try:
                        return await caption_provider.analyze(
                            path, contexts.get(resource_id)
                        )
                    except Exception as exc:  # noqa: BLE001 - returned to ordered loop
                        return exc

            tasks = [
                asyncio.create_task(analyze_one(rid, path)) for rid, path in images
            ]

            failed = job.failed
            previous_done = job.done
            consecutive_failures = 0
            repeat_failures = 0
            try:
                for index, (resource_id, path) in enumerate(images, start=1):
                    try:
                        result = await tasks[index - 1]
                        if isinstance(result, Exception):
                            raise result
                        if keys[resource_id] != analysis_key(path, model, PROMPT_VERSION) or keys[resource_id] is None:
                            raise ValueError("图片在识别过程中发生变化")
                        document = result
                    except Exception as exc:
                        kind = self._failure_kind(exc)
                        fallback_document = None
                        if kind == "token_repeat_limit" and anime_tagger.is_installed():
                            try:
                                fallback_document = await asyncio.to_thread(
                                    anime_tagger.anime_tagger.analyze, path
                                )
                            except Exception as fallback_error:
                                logger.warning(
                                    "anime fallback failed for resource %s: %s",
                                    resource_id,
                                    fallback_error,
                                )
                        if fallback_document is not None:
                            document = fallback_document
                            repeat_failures = 0
                            logger.info(
                                "AI caption job %s used anime fallback for resource=%s",
                                job.id,
                                resource_id,
                            )
                        else:
                            failed += 1
                            if kind == "token_repeat_limit":
                                repeat_failures += 1
                            else:
                                repeat_failures = 0
                            if isinstance(exc, (httpx.HTTPStatusError, ValueError)):
                                consecutive_failures = 0
                            else:
                                consecutive_failures += 1
                            detail = str(exc)
                            await record_result(session, resource_id, 'caption', caption_provider.model,
                                                error=detail or type(exc).__name__)
                            await image_work.complete(session, job.id, resource_id, failed=True)
                            await asyncio.to_thread(
                                self._archive_failure, job.id, resource_id, path, kind, detail
                            )
                            if isinstance(exc, httpx.HTTPStatusError) and exc.response is not None:
                                detail = f"{detail} | response={exc.response.text[:800]}"
                            logger.warning(
                                "AI caption job %s failed kind=%s resource=%s path=%s: %s",
                                job.id,
                                kind,
                                resource_id,
                                path,
                                detail,
                                exc_info=True,
                            )
                            jobs.update(
                                job,
                                done=previous_done + index,
                                failed=failed,
                                message=f"已处理 {previous_done + index}/{job.total}，失败 {failed} 张：{exc}",
                            )
                            if consecutive_failures >= 3:
                                count = await image_work.fail_pending(session, job.id)
                                jobs.update(job, done=job.done + count, failed=job.failed + count)
                                raise RuntimeError(
                                    f"连续 {consecutive_failures} 张分析失败，任务已停止：{exc}"
                                ) from exc
                            if repeat_failures >= 10:
                                count = await image_work.fail_pending(session, job.id)
                                jobs.update(job, done=job.done + count, failed=job.failed + count)
                                hint = (
                                    "可安装 WD14 动漫标签模型作为兜底"
                                    if not anime_tagger.is_installed()
                                    else "WD14 兜底也未能处理这批图片"
                                )
                                raise RuntimeError(
                                    "连续 10 张图片触发 token repeat limit；"
                                    f"当前视觉模型可能不适合这批图片，任务已暂停。{hint}"
                                )
                            continue

                    consecutive_failures = 0
                    await session.execute(
                        text(
                            "INSERT INTO ai_documents "
                            "(resource_id, caption, short_caption, tags_json, attributes_json, ocr_text, "
                            "model_id, prompt_version, status, updated_at, input_key) "
                            "VALUES (:resource_id, :caption, :short_caption, :tags, :attributes, :ocr, "
                            ":model, :prompt_version, 'ready', datetime('now'), :input_key) "
                            "ON CONFLICT(resource_id) DO UPDATE SET "
                            "caption = excluded.caption, short_caption = excluded.short_caption, "
                            "tags_json = excluded.tags_json, attributes_json = excluded.attributes_json, "
                            "ocr_text = excluded.ocr_text, model_id = excluded.model_id, "
                            "prompt_version = excluded.prompt_version, status = 'ready', "
                            "updated_at = datetime('now'), input_key = excluded.input_key"
                        ),
                        {
                            "resource_id": resource_id,
                            "caption": document.caption,
                            "short_caption": document.short_caption,
                            "tags": json.dumps(document.tags, ensure_ascii=False),
                            "attributes": json.dumps(document.attributes, ensure_ascii=False),
                            "ocr": document.ocr_text,
                            "model": document.model_id,
                            "prompt_version": document.prompt_version,
                            "input_key": keys[resource_id],
                        },
                    )
                    await session.execute(
                        text("DELETE FROM ai_tags WHERE resource_id = :id"),
                        {"id": resource_id},
                    )
                    tag_source = "wd14" if document.model_id == anime_tagger.MODEL_ID else "vlm"
                    for tag in dict.fromkeys(document.tags):
                        if not tag:
                            continue
                        await session.execute(
                            text(
                                "INSERT OR IGNORE INTO ai_tags "
                                "(resource_id, tag, category, confidence, source, model_id) "
                                "VALUES (:resource_id, :tag, NULL, NULL, :source, :model)"
                            ),
                            {
                                "resource_id": resource_id,
                                "tag": tag,
                                "source": tag_source,
                                "model": document.model_id,
                            },
                        )
                    await record_result(session, resource_id, 'caption', document.model_id, input_key=keys[resource_id])
                    await image_work.complete(session, job.id, resource_id, failed=False)
                    jobs.update(job, done=previous_done + index, failed=failed,
                                message=f"已分析 {previous_done + index}/{job.total}")
                jobs.update(job, failed=failed, message=f"完成：成功 {job.done - failed} 张，失败 {failed} 张")
            finally:
                for task in tasks:
                    if not task.done():
                        task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
