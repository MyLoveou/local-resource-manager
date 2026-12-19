"""AIService 索引 mixin：向量/属性索引构建与属性过滤。"""
from __future__ import annotations

from pathlib import Path

from sqlalchemy import text

from app.ai.application.errors import AIServiceError
from app.ai.application.image_index import encode_labels, index_image_batches
from app.ai.application.image_source import VECTOR_PROCESSOR, image_paths, pending_inputs
from app.ai.application.index_versions import clear_stage, publish_version
from app.ai.application.jobs import Job, jobs
from app.ai.application.query import AttributeFilter
from app.ai.application.schemas import AIJob
from app.ai.application.service_jobs import job_schema
from app.ai.infrastructure.model_store import MODEL_ID, is_installed
from app.ai.infrastructure.runtime import runtime
from app.shared.db.db import get_session_factory
from app.shared.log import operations_logger


class IndexingMixin:
    """图片语义索引构建（全量/增量）与 AI 属性过滤。"""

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
