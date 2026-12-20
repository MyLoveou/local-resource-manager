"""AI 助手 API：设置、对话（含历史持久化）与流式回复。

由 `app.ai.api.router` include 进 AI 路由组，因此对外路径仍是 `/ai/assistant/*`。
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.application.assistant import load_config, reply as assistant_reply, save_config
from app.ai.application.assistant_history import (
    DEFAULT_HISTORY_LIMIT,
    MAX_MESSAGES,
    clear_history,
    list_history,
    save_exchange,
)
from app.ai.application.schemas import (
    AssistantChatRequest,
    AssistantHistoryClearResult,
    AssistantHistoryMessage,
    AssistantReply,
    AssistantSettings,
    AssistantSettingsUpdate,
)
from app.shared.db.db import get_session
from app.shared.log import logger

router = APIRouter(tags=["ai"])

STREAM_CHUNK_SIZE = 8


def _last_user_message(messages: list[dict[str, str]]) -> str:
    for message in reversed(messages):
        if message.get("role") == "user":
            return str(message.get("content") or "")
    return ""


async def _persist_exchange(
    session: AsyncSession, messages: list[dict[str, str]], reply_text: str
) -> None:
    """持久化一轮问答；历史写失败不应拖垮聊天本身。"""
    try:
        await save_exchange(session, _last_user_message(messages), reply_text)
    except Exception as exc:  # noqa: BLE001 - 历史只是增强能力
        logger.info("AI 助手历史保存失败: %s", type(exc).__name__)


async def _sse_stream(text: str) -> AsyncIterator[str]:
    """按字符分块发送 SSE；小块 + sleep(0) 让前端尽快看到首字，又不明显拖慢。"""
    for index in range(0, len(text), STREAM_CHUNK_SIZE):
        delta = text[index : index + STREAM_CHUNK_SIZE]
        yield f"data: {json.dumps({'delta': delta}, ensure_ascii=False)}\n\n"
        await asyncio.sleep(0)
    yield "data: [DONE]\n\n"


@router.get("/assistant/settings", response_model=AssistantSettings)
async def assistant_settings(session: AsyncSession = Depends(get_session)) -> AssistantSettings:
    return AssistantSettings(**await load_config(session))


@router.put("/assistant/settings", response_model=AssistantSettings)
async def update_assistant_settings(
    body: AssistantSettingsUpdate, session: AsyncSession = Depends(get_session)
) -> AssistantSettings:
    config = await save_config(session, body.model_dump())
    return AssistantSettings(**config)


@router.post("/assistant/chat", response_model=AssistantReply)
async def assistant_chat(
    body: AssistantChatRequest, session: AsyncSession = Depends(get_session)
) -> AssistantReply:
    messages = [message.model_dump() for message in body.messages]
    text, fallback, config = await assistant_reply(session, messages)
    await _persist_exchange(session, messages, text)
    return AssistantReply(
        reply=text,
        fallback=fallback,
        provider=config.get("provider", ""),
        model=config.get("model", ""),
    )


@router.post("/assistant/stream")
async def assistant_stream(
    body: AssistantChatRequest, session: AsyncSession = Depends(get_session)
) -> StreamingResponse:
    messages = [message.model_dump() for message in body.messages]
    text, _fallback, _config = await assistant_reply(session, messages)
    await _persist_exchange(session, messages, text)
    return StreamingResponse(
        _sse_stream(text),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/assistant/history", response_model=list[AssistantHistoryMessage])
async def assistant_history(
    limit: int = Query(default=DEFAULT_HISTORY_LIMIT, ge=1, le=MAX_MESSAGES),
    session: AsyncSession = Depends(get_session),
) -> list[AssistantHistoryMessage]:
    rows = await list_history(session, limit)
    return [AssistantHistoryMessage(**row) for row in rows]


@router.delete("/assistant/history", response_model=AssistantHistoryClearResult)
async def delete_assistant_history(
    session: AsyncSession = Depends(get_session),
) -> AssistantHistoryClearResult:
    return AssistantHistoryClearResult(deleted=await clear_history(session))
