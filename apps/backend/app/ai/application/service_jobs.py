"""AIService 任务 mixin：任务查询/清空、模型安装与 VLM 拉取。"""
from __future__ import annotations

import asyncio

from sqlalchemy import text

from app.ai.application.errors import AIServiceError
from app.ai.application.jobs import Job, jobs
from app.ai.application.schemas import AIJob
from app.ai.infrastructure import anime_tagger
from app.ai.infrastructure import person_detector
from app.ai.infrastructure.caption_provider import caption_provider
from app.ai.infrastructure.model_store import download_model, is_installed
from app.ai.infrastructure.runtime import runtime
from app.shared.db.db import get_session_factory
from app.shared.log import operations_logger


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


class JobsMixin:
    """AI 任务查询/清空，Embedding/动漫标签模型安装，Ollama 拉取 VLM。"""

    async def clear_jobs(self) -> None:
        if jobs.has_active():
            raise AIServiceError("有 AI 任务运行时不能清空历史")
        await self.session.execute(text("DELETE FROM ai_jobs"))
        await self.session.execute(text("DELETE FROM ai_image_work"))
        await self.session.commit()
        operations_logger.info("ai.jobs.clear")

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
