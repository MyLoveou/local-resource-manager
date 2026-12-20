"""AIService 运行时设置 mixin：Ollama/VLM 运行时、性能与并发设置。"""
from __future__ import annotations

import asyncio
from pathlib import Path

from sqlalchemy import text

from app.ai.application.errors import AIServiceError
from app.ai.application.schemas import (
    AIDeviceInfo,
    AIPerformance,
    AIPerformancePatch,
    AIStatus,
    AIVLMRuntime,
)
from app.ai.infrastructure import ollama_runtime
from app.ai.infrastructure import device_info as device_hints
from app.ai.infrastructure.caption_provider import caption_provider
from app.shared.log import operations_logger


class RuntimeMixin:
    """Ollama 可执行文件/运行时、VLM 选择与性能并发偏好。"""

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
