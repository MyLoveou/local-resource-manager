"""AI model status, indexing and semantic search.

AIService 对外入口保持不变；实现按职责拆到同目录的 service_*.py mixin：
状态/建议（service_status）、运行时（service_runtime）、任务（service_jobs）、
索引（service_indexing）、批处理（service_batch），检索在 search.py。

下方保留原模块级 import：它们曾随 service.py 暴露给外部 import / patch，
拆分为 mixin 后仅作兼容导出（实现代码使用各自 mixin 模块的绑定）。
"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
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

from app.ai.application.service_batch import CaptionBatchMixin
from app.ai.application.service_indexing import IndexingMixin
from app.ai.application.service_jobs import JobsMixin, job_schema
from app.ai.application.service_runtime import RuntimeMixin
from app.ai.application.service_status import StatusMixin, _model_info


class AIService(
    SearchMixin,
    StatusMixin,
    RuntimeMixin,
    JobsMixin,
    IndexingMixin,
    CaptionBatchMixin,
):
    """AI 用例门面：状态/运行时/任务/索引/批处理/搜索。"""

    def text_embeddings_available(self) -> bool:
        return is_installed() and runtime.dependency_ready()

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
