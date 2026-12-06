"""AI model status, indexing and semantic search."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime

import httpx
from pathlib import Path

from sqlalchemy import distinct, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.application.errors import AIServiceError
from app.ai.application.jobs import Job, jobs
from app.ai.application.image_results import record_result
from app.ai.application.image_index import encode_labels, index_image_batches
from app.ai.application.index_versions import clear_stage, publish_version
from app.ai.application.image_source import VECTOR_PROCESSOR, analysis_key, image_paths, pending_inputs
from app.ai.application import image_work
from app.ai.application.query import AttributeFilter
from app.ai.application.search import SearchMixin
from app.ai.application.schemas import (
    AIJob,
    AIModelInfo,
    AIDeviceInfo,
    AIPerformance,
    AIPerformancePatch,
    AIStatus,
    AIVLMModelInfo,
    AIVLMRuntime,
)
from app.ai.infrastructure import ollama_runtime
from app.ai.infrastructure import anime_tagger
from app.ai.infrastructure import device_info as device_hints
from app.ai.infrastructure.model_store import (
    MODEL_DIM,
    MODEL_ID,
    MODEL_NAME,
    download_model,
    installed_size,
    is_installed,
)
from app.ai.infrastructure.caption_provider import PROMPT_VERSION, caption_provider
from app.ai.infrastructure.person_detector import person_detector
from app.ai.infrastructure.runtime import runtime
from app.library.domain.models import ResourceStatus, ResourceType
from app.library.infrastructure.media_paths import resource_thumb_url
from app.library.infrastructure.orm import FileRow, ResourceRow
from app.shared.config import settings
from app.shared.db.db import get_session_factory
from app.shared.log import logger, operations_logger

def job_schema(job: Job) -> AIJob:
    return AIJob(
        id=job.id,
        kind=job.kind,
        status=job.status,
        total=job.total,
        done=job.done,
        failed=job.failed,
        percent=job.percent,
        message=job.message,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


def _model_info() -> AIModelInfo:
    return AIModelInfo(
        id=MODEL_ID,
        name=MODEL_NAME,
        installed=is_installed(),
        dim=MODEL_DIM,
        size_bytes=installed_size(),
    )


class AIService(SearchMixin):
    def text_embeddings_available(self) -> bool:
        return is_installed() and runtime.dependency_ready()

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def status(self) -> AIStatus:
        total = await self.session.scalar(
            select(func.count(distinct(ResourceRow.id)))
            .select_from(ResourceRow)
            .join(FileRow, FileRow.resource_id == ResourceRow.id)
            .where(
                ResourceRow.type == ResourceType.IMAGE.value,
                ResourceRow.status == ResourceStatus.ACTIVE.value,
                FileRow.role == "primary",
            )
        )
        indexed = await self.session.scalar(
            text("SELECT COUNT(*) FROM ai_vectors WHERE model_id = :model"),
            {"model": MODEL_ID},
        )
        updated = await self.session.scalar(
            text("SELECT MAX(updated_at) FROM ai_vectors WHERE model_id = :model"),
            {"model": MODEL_ID},
        )
        person_count_indexed = await self.session.scalar(
            text("SELECT COUNT(*) FROM ai_attributes WHERE feature = 'person_count'")
        )
        caption_indexed = await self.session.scalar(
            text("SELECT COUNT(*) FROM ai_documents")
        )
        stored_model = await self.session.scalar(
            text("SELECT value FROM ai_preferences WHERE key = 'vlm_model'")
        )
        if stored_model:
            caption_provider.model = str(stored_model)
        vlm_runtime_ready = await caption_provider.runtime_available()
        details = (
            await caption_provider.list_model_details() if vlm_runtime_ready else []
        )
        ready = await caption_provider.available()
        return AIStatus(
            dependency_ready=runtime.dependency_ready(),
            model=_model_info(),
            indexed=int(indexed or 0),
            total=int(total or 0),
            person_count_indexed=int(person_count_indexed or 0),
            caption_ready=ready,
            caption_model=caption_provider.model if ready else "",
            caption_indexed=int(caption_indexed or 0),
            vlm_runtime_ready=vlm_runtime_ready,
            vlm_provider=caption_provider.provider,
            anime_tagger_ready=anime_tagger.is_installed(),
            anime_tagger_size=anime_tagger.installed_size(),
            vlm_models=[str(item["name"]) for item in details],
            vlm_model_details=[
                AIVLMModelInfo(
                    name=str(item["name"]),
                    size_bytes=int(item.get("size_bytes") or 0),
                    capabilities=list(item.get("capabilities") or []),
                    supports_vision=bool(item.get("supports_vision")),
                    selected=bool(item.get("selected")),
                )
                for item in details
            ],
            index_updated_at=str(updated) if updated else None,
        )

    async def list_jobs(self, limit: int = 20) -> list[AIJob]:
        rows = (
            await self.session.execute(
                text(
                    "SELECT id, kind, status, total, done, failed, message, "
                    "created_at, updated_at FROM ai_jobs "
                    "ORDER BY created_at DESC LIMIT :limit"
                ),
                {"limit": max(1, min(limit, 100))},
            )
        ).all()
        return [
            AIJob(
                id=row[0],
                kind=row[1],
                status=row[2],
                total=int(row[3] or 0),
                done=int(row[4] or 0),
                failed=int(row[5] or 0),
                percent=(
                    max(0, min(100, round(int(row[4] or 0) * 100 / int(row[3]))))
                    if int(row[3] or 0) > 0
                    else None
                ),
                message=str(row[6] or ""),
                created_at=str(row[7]),
                updated_at=str(row[8]),
            )
            for row in rows
        ]

    async def suggestions(self, limit: int = 30, offset: int = 0) -> list:
        rows = (
            await self.session.execute(
                text(
                    "SELECT d.resource_id, r.title, d.caption, d.short_caption, "
                    "d.tags_json FROM ai_documents d "
                    "JOIN resources r ON r.id = d.resource_id "
                    "WHERE r.status = 'active' ORDER BY d.resource_id"
                )
            )
        ).all()
        tag_rows = (
            await self.session.execute(
                text(
                    "SELECT ai.resource_id, ai.tag "
                    "FROM ai_tags ai JOIN resources r ON r.id = ai.resource_id "
                    "WHERE ai.source IN ('vlm', 'wd14') AND r.status = 'active' "
                    "AND EXISTS (SELECT 1 FROM tags t WHERE t.name = ai.tag) "
                    "AND NOT EXISTS (SELECT 1 FROM resource_tags rt "
                    "JOIN tags t ON t.id = rt.tag_id "
                    "WHERE rt.resource_id = ai.resource_id AND t.name = ai.tag"
                    ") ORDER BY ai.resource_id, ai.tag"
                )
            )
        ).all()
        tags_by_resource: dict[int, list[str]] = {}
        for resource_id, tag in tag_rows:
            values = tags_by_resource.setdefault(int(resource_id), [])
            if tag and tag not in values:
                values.append(str(tag))

        media_rows = (
            await self.session.execute(
                text(
                    "SELECT f.resource_id, f.id, f.role FROM files f "
                    "JOIN resources r ON r.id = f.resource_id "
                    "WHERE r.status = 'active' AND f.role IN ('thumbnail', 'primary') "
                    "ORDER BY CASE WHEN f.role = 'thumbnail' THEN 0 ELSE 1 END, f.id"
                )
            )
        ).all()
        thumbnails: dict[int, str] = {}
        for resource_id, file_id, role in media_rows:
            rid = int(resource_id)
            if rid in thumbnails:
                continue
            thumbnails[rid] = resource_thumb_url(
                rid, int(file_id) if role == "thumbnail" else None
            )

        character_rows = (
            await self.session.execute(
                text("SELECT id, name FROM characters ORDER BY id")
            )
        ).all()
        character_aliases: dict[int, list[str]] = {}
        for character_id, alias in (
            await self.session.execute(
                text("SELECT character_id, alias FROM character_aliases")
            )
        ).all():
            character_aliases.setdefault(int(character_id), []).append(str(alias))
        person_rows = (
            await self.session.execute(text("SELECT id, name FROM persons ORDER BY id"))
        ).all()
        person_aliases: dict[int, list[str]] = {}
        for person_id, alias in (
            await self.session.execute(
                text("SELECT person_id, alias FROM person_aliases")
            )
        ).all():
            person_aliases.setdefault(int(person_id), []).append(str(alias))
        collection_rows = (
            await self.session.execute(
                text("SELECT id, title, description FROM collections ORDER BY id")
            )
        ).all()

        existing_characters = set(
            (
                await self.session.execute(
                    text("SELECT resource_id, character_id FROM resource_characters")
                )
            ).all()
        )
        existing_persons = set(
            (
                await self.session.execute(
                    text("SELECT resource_id, person_id FROM resource_persons")
                )
            ).all()
        )
        existing_collections = set(
            (
                await self.session.execute(
                    text("SELECT resource_id, collection_id FROM collection_items")
                )
            ).all()
        )

        grouped: dict[int, dict] = {}
        for resource_id, title, caption, short_caption, tags_json in rows:
            rid = int(resource_id)
            text_blob = " ".join(
                str(value or "") for value in (caption, short_caption, tags_json)
            ).lower()
            item = grouped.setdefault(
                rid,
                {
                    "resource_id": rid,
                    "title": str(title),
                    "thumbnail_path": thumbnails.get(rid),
                    "tags": tags_by_resource.get(rid, [])[:12],
                    "characters": [],
                    "persons": [],
                    "collections": [],
                },
            )
            for character_id, name in character_rows:
                names = [str(name), *character_aliases.get(int(character_id), [])]
                if (rid, int(character_id)) in existing_characters:
                    continue
                if any(len(value.strip()) >= 2 and value.strip().lower() in text_blob for value in names):
                    if len(item["characters"]) < 3:
                        item["characters"].append(
                            {"id": int(character_id), "name": str(name)}
                        )
            for person_id, name in person_rows:
                names = [str(name), *person_aliases.get(int(person_id), [])]
                if (rid, int(person_id)) in existing_persons:
                    continue
                if any(len(value.strip()) >= 2 and value.strip().lower() in text_blob for value in names):
                    if len(item["persons"]) < 3:
                        item["persons"].append({"id": int(person_id), "name": str(name)})
            for collection_id, collection_title, description in collection_rows:
                if (rid, int(collection_id)) in existing_collections:
                    continue
                names = [str(collection_title)]
                if description:
                    names.append(str(description))
                if any(len(value.strip()) >= 2 and value.strip().lower() in text_blob for value in names):
                    if len(item["collections"]) < 3:
                        item["collections"].append(
                            {"id": int(collection_id), "name": str(collection_title)}
                        )

        result = [
            item
            for item in grouped.values()
            if item["tags"] or item["characters"] or item["persons"] or item["collections"]
        ]
        size = max(1, min(limit, 100))
        start = max(0, offset)
        return result[start : start + size]

    async def vlm_runtime_status(self) -> AIVLMRuntime:
        preferred = await self.session.scalar(
            text("SELECT value FROM ai_preferences WHERE key = 'ollama_bin'")
        )
        data = await ollama_runtime.runtime_status(str(preferred or ""))
        return AIVLMRuntime(**data)

    async def select_ollama_binary(self, path: str) -> AIVLMRuntime:
        raw = path.strip()
        operations_logger.info("ai.ollama.select path=%s", raw)
        candidate = Path(raw).expanduser()
        if not raw or not candidate.is_file():
            raise AIServiceError("无效的 Ollama 程序路径，请选择 ollama.exe", 400)
        await self.session.execute(
            text(
                "INSERT INTO ai_preferences (key, value, updated_at) "
                "VALUES ('ollama_bin', :value, datetime('now')) "
                "ON CONFLICT(key) DO UPDATE SET "
                "value = excluded.value, updated_at = datetime('now')"
            ),
            {"value": str(candidate.resolve())},
        )
        await self.session.commit()
        return await self.vlm_runtime_status()

    async def start_ollama_runtime(self) -> AIVLMRuntime:
        operations_logger.info("ai.ollama.start")
        preferred = await self.session.scalar(
            text("SELECT value FROM ai_preferences WHERE key = 'ollama_bin'")
        )
        binary = ollama_runtime.detect_binary(str(preferred or ""))
        if not binary:
            raise AIServiceError("未检测到 Ollama，请先安装或指定 ollama.exe", 400)
        try:
            data = await ollama_runtime.start_runtime(binary)
        except Exception as exc:
            raise AIServiceError(str(exc) or "Ollama 启动失败", 400) from exc
        return AIVLMRuntime(**data)

    async def clear_jobs(self) -> None:
        if jobs.has_active():
            raise AIServiceError("有 AI 任务运行时不能清空历史")
        await self.session.execute(text("DELETE FROM ai_jobs"))
        await self.session.execute(text("DELETE FROM ai_image_work"))
        await self.session.commit()
        operations_logger.info("ai.jobs.clear")

    async def performance(self) -> AIPerformance:
        info = await asyncio.to_thread(device_hints.device_info)
        recommended = device_hints.recommendation(info)
        stored_mode = await self.session.scalar(
            text("SELECT value FROM ai_preferences WHERE key = 'ai_concurrency_mode'")
        )
        stored_manual = await self.session.scalar(
            text("SELECT value FROM ai_preferences WHERE key = 'ai_concurrency'")
        )
        mode = str(stored_mode or "balanced").strip().lower()
        if mode not in {"safe", "balanced", "max", "manual"}:
            mode = "balanced"
        try:
            manual = max(1, min(4, int(stored_manual or recommended["balanced"])))
        except (TypeError, ValueError):
            manual = recommended["balanced"]
        effective = manual if mode == "manual" else recommended.get(mode, 1)
        return AIPerformance(
            device=AIDeviceInfo(**info),
            mode=mode,
            manual=manual,
            effective=max(1, min(4, int(effective))),
            **recommended,
        )

    async def update_performance(self, patch: AIPerformancePatch) -> AIPerformance:
        values: dict[str, str] = {}
        if patch.mode is not None:
            mode = patch.mode.strip().lower()
            if mode not in {"safe", "balanced", "max", "manual"}:
                raise AIServiceError("无效的 AI 并发模式", 400)
            values["ai_concurrency_mode"] = mode
        if patch.manual is not None:
            values["ai_concurrency"] = str(max(1, min(4, int(patch.manual))))
        for key, value in values.items():
            await self.session.execute(
                text(
                    "INSERT INTO ai_preferences (key, value, updated_at) "
                    "VALUES (:key, :value, datetime('now')) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value, "
                    "updated_at = datetime('now')"
                ),
                {"key": key, "value": value},
            )
        await self.session.commit()
        return await self.performance()

    async def effective_concurrency(self) -> int:
        performance = await self.performance()
        return performance.effective

    async def select_vlm(self, model: str) -> AIStatus:
        model = model.strip()
        operations_logger.info("ai.vlm.select model=%s", model)
        if not model:
            raise AIServiceError("模型名称不能为空")
        try:
            await caption_provider.select_model(model)
        except ValueError as exc:
            raise AIServiceError(str(exc), 400) from exc
        await self.session.execute(
            text(
                "INSERT INTO ai_preferences (key, value, updated_at) "
                "VALUES ('vlm_model', :value, datetime('now')) "
                "ON CONFLICT(key) DO UPDATE SET "
                "value = excluded.value, updated_at = datetime('now')"
            ),
            {"value": model},
        )
        await self.session.commit()
        return await self.status()

    async def get_job(self, job_id: str) -> AIJob:
        job = jobs.get(job_id)
        if job is None:
            raise AIServiceError("AI 任务不存在", 404)
        return job_schema(job)


    async def install_model(self) -> AIJob:
        operations_logger.info("ai.model.install requested")
        if is_installed():
            raise AIServiceError("AI 模型已安装")
        if jobs.has_active():
            raise AIServiceError("已有 AI 任务在运行")
        job = jobs.create("install")
        jobs.start(job, self._run_install)
        return job_schema(job)

    async def _run_install(self, job: Job) -> None:
        def progress(done: int, total: int) -> None:
            jobs.update(job, total=total, done=done, message="正在下载模型")

        await download_model(progress)
        await asyncio.to_thread(runtime.reload)
        await asyncio.to_thread(person_detector.reload)
        jobs.update(job, done=job.total or job.done, message="模型安装完成")

    async def build_index(self, full: bool = False) -> AIJob:
        operations_logger.info("ai.index.requested full=%s", full)
        if not is_installed():
            raise AIServiceError("请先安装 AI 模型")
        if not runtime.dependency_ready():
            raise AIServiceError("缺少 AI 运行依赖，请重新安装后端依赖")
        if jobs.has_active_group("index"):
            raise AIServiceError("已有索引任务在运行")
        job = jobs.create("index", group="index")
        jobs.start(job, lambda current: self._run_index(current, full))
        return job_schema(job)

    async def _run_index(self, job: Job, full: bool = False) -> None:
        factory = get_session_factory()
        async with factory() as session:
            if full:
                await clear_stage(session)

            async def remaining_images(exclude: set[int]) -> list[tuple[int, Path]]:
                candidates = [(rid, path) for rid, path in await image_paths(session, thumbnails=True)
                              if rid not in exclude]
                if full:
                    return candidates
                return await pending_inputs(
                    session, "vector", MODEL_ID, VECTOR_PROCESSOR, paths=candidates,
                )

            images = await remaining_images(set())
            jobs.update(
                job,
                total=len(images),
                done=0,
                message="准备建立索引" if full else "准备增量索引",
            )
            label_vectors = await encode_labels()
            processed: set[int] = set()
            await index_image_batches(
                session, job, images, label_vectors, processed, stage=full
            )

            # Resources can be imported while an index run is active. Catch
            # them up before reporting completion, so a follow-up import does
            # not require the user to remember to index again.
            for _ in range(2):
                missing = await remaining_images(processed)
                if not missing:
                    break
                jobs.update(
                    job,
                    total=len(processed) + len(missing),
                    message=f"发现 {len(missing)} 张新增图片，继续补索引",
                )
                await index_image_batches(
                    session, job, missing, label_vectors, processed, stage=full
                )

            remaining = await remaining_images(processed)
            if full:
                if job.failed:
                    await clear_stage(session)
                    raise AIServiceError(f"有 {job.failed} 张图片无法重建，已保留当前索引")
                await publish_version(session, job.id)
            if remaining:
                jobs.update(
                    job,
                    message=f"索引完成，仍有 {len(remaining)} 张新增图片待索引",
                )
            else:
                jobs.update(job, message=f"索引完成，共 {len(processed)} 张")

    async def _filter_resource_ids(
        self, filters: list[AttributeFilter]
    ) -> set[int] | None:
        if not filters:
            return None
        sets: list[set[int]] = []
        for item in filters:
            params: dict[str, object] = {"value": item.value}
            if item.feature == "person_count":
                condition = "feature = 'person_count'"
                if item.op == "eq":
                    condition += " AND value_num = :value"
                elif item.op == "gte":
                    condition += " AND value_num >= :value"
                elif item.op == "lte":
                    condition += " AND value_num <= :value"
                else:
                    continue
            elif item.feature == "orientation":
                condition = "feature = 'orientation' AND value_text = :value"
            else:
                continue
            rows = (
                await self.session.execute(
                    text(f"SELECT resource_id FROM ai_attributes WHERE {condition}"),
                    params,
                )
            ).scalars()
            sets.append(set(rows))
        if not sets:
            return None
        return set.intersection(*sets)

    async def _label_resource_ids(self, labels: list[str]) -> set[int] | None:
        if not labels:
            return None
        features = [f"label:{label}" for label in labels]
        placeholders = ", ".join(f":feature{index}" for index in range(len(features)))
        params = {f"feature{index}": feature for index, feature in enumerate(features)}
        rows = (
            await self.session.execute(
                text(
                    "SELECT DISTINCT resource_id FROM ai_attributes "
                    f"WHERE feature IN ({placeholders}) AND value_num >= 0.30"
                ),
                params,
            )
        ).scalars()
        return set(rows)

    async def install_anime_tagger(self) -> AIJob:
        operations_logger.info("ai.anime_tagger.install requested")
        if anime_tagger.is_installed():
            raise AIServiceError("动漫标签模型已安装")
        if jobs.has_active():
            raise AIServiceError("已有 AI 任务进行中")
        job = jobs.create("anime-install")
        jobs.start(job, self._run_anime_install)
        return job_schema(job)

    async def _run_anime_install(self, job: Job) -> None:
        def progress(done: int, total: int) -> None:
            jobs.update(job, total=total, done=done, message="正在下载模型文件")

        await anime_tagger.download(progress)
        jobs.update(job, done=job.total or job.done, message="动漫标签模型安装完成")

    async def pull_vlm(self, model: str) -> AIJob:
        operations_logger.info("ai.vlm.pull model=%s", model)
        model = model.strip()
        if not model:
            raise AIServiceError("模型名称不能为空")
        if not await caption_provider.runtime_available():
            raise AIServiceError("未检测到 Ollama，请先启动本地 VLM 服务")
        if jobs.has_active():
            raise AIServiceError("已有 AI 任务在运行")
        job = jobs.create("vlm-pull")
        jobs.start(job, lambda current: self._run_pull(current, model))
        return job_schema(job)

    async def _run_pull(self, job: Job, model: str) -> None:
        def progress(done: int, total: int, message: str) -> None:
            jobs.update(job, done=done, total=total, message=message)

        await caption_provider.pull(model, progress)
        async with get_session_factory()() as session:
            await session.execute(
                text(
                    "INSERT INTO ai_preferences (key, value, updated_at) "
                    "VALUES ('vlm_model', :value, datetime('now')) "
                    "ON CONFLICT(key) DO UPDATE SET "
                    "value = excluded.value, updated_at = datetime('now')"
                ),
                {"value": model},
            )
            await session.commit()
        jobs.update(job, done=job.total or job.done, message=f"模型 {model} 下载完成")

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
