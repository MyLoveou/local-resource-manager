"""轻量 AI 助手：配置存取、模型调用（含工具）与离线兜底。

设计约束：
- 模型调用失败不抛异常，降级为固定帮助文本，聊天窗口永远有回复。
- 配置存 `ai_preferences` 的 `assistant_config`；对话历史存迁移 0066 的 `assistant_messages`。
- pytest 下不发真实网络请求（见经验 29）。`_call` 是普通（无工具）回复的独立入口，
  既是工具调用失败后的退路，也保留了既有测试对 `assistant._call` 的 patch 点。
"""

from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.application.assistant_llm import chat_with_tools, plain_chat
from app.shared.config import settings

CONFIG_KEY = "assistant_config"

FALLBACK = (
    "我暂时连不上本地模型，但可以先按内置说明回答：\n"
    "· 导入：顶栏「导入」选择文件或文件夹，导入后在库中查看。\n"
    "· 刮削：视频/番剧/电影/小说可在详情页或批量菜单里刮削元数据。\n"
    "· 搜索：顶栏全局搜索支持标题、标签、人物；/search 查看全部结果。\n"
    "· 组织：分类是类型内分类法，标签全局，合集可跨类型。\n"
    "· 图片：时间线、地图、连拍堆叠、双图对比都在图片库里。\n"
    "· 游戏：启动游戏会记录会话时长，可在详情页查看统计。\n"
    "要接真实模型，在设置里填写 Ollama 或 OpenAI 兼容服务的地址与模型。"
)


def _defaults() -> dict[str, str]:
    provider = (settings.vlm_provider or "ollama").strip().lower()
    base = (settings.vlm_base_url or settings.vlm_url or "http://127.0.0.1:11434").rstrip("/")
    return {
        "provider": provider,
        "base_url": base,
        "model": settings.vlm_model or "",
        "api_key": settings.vlm_api_key or "",
    }


async def load_config(session: AsyncSession) -> dict[str, str]:
    config = _defaults()
    row = (
        await session.execute(
            text("SELECT value FROM ai_preferences WHERE key = :key"), {"key": CONFIG_KEY}
        )
    ).first()
    if row and row[0]:
        try:
            stored = json.loads(str(row[0]))
        except json.JSONDecodeError:
            stored = {}
        if isinstance(stored, dict):
            for key in config:
                value = stored.get(key)
                if isinstance(value, str) and value.strip():
                    config[key] = value.strip()
    return config


async def save_config(session: AsyncSession, config: dict[str, str]) -> dict[str, str]:
    merged = _defaults()
    for key in merged:
        value = config.get(key)
        if isinstance(value, str):
            merged[key] = value.strip()
    await session.execute(
        text(
            "INSERT INTO ai_preferences (key, value, updated_at) VALUES (:key, :value, datetime('now')) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at"
        ),
        {"key": CONFIG_KEY, "value": json.dumps(merged, ensure_ascii=False)},
    )
    await session.commit()
    return merged


async def _call(config: dict[str, str], messages: list[dict[str, str]]) -> str | None:
    """普通（无工具）模型调用；工具调用失败时作为退路，也便于测试 patch。"""
    return await plain_chat(config, messages)


async def reply(
    session: AsyncSession, messages: list[dict[str, str]]
) -> tuple[str, bool, dict[str, str]]:
    """生成助手回复：先尝试带工具的调用，再退回普通调用，最后用内置说明兜底。"""
    config = await load_config(session)
    text, retry_plain = await chat_with_tools(session, config, messages)
    if text:
        return text, False, config
    if retry_plain:
        text = await _call(config, messages)
        if text:
            return text, False, config
    return FALLBACK, True, config
