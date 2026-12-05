"""AI 助手本地工具：库统计与最近导入。

- 工具只读本地 SQLite，不触网；执行失败也返回 JSON 错误体，交给模型继续组织回答。
- `TOOL_SCHEMAS` 直接作为 OpenAI `tools` 字段；Ollama /api/chat 使用同一套 function schema。
"""

from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

LIBRARY_STATS = "library_stats"
RECENT_RESOURCES = "recent_resources"
RECENT_DEFAULT_LIMIT = 5
RECENT_MAX_LIMIT = 50

TOOL_SCHEMAS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": LIBRARY_STATS,
            "description": "统计资源库中 active 状态的资源数量，按资源类型分组。",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": RECENT_RESOURCES,
            "description": "列出最近导入的 active 资源标题与类型。",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "返回条数，默认 5，最大 50。",
                        "minimum": 1,
                        "maximum": RECENT_MAX_LIMIT,
                    }
                },
                "additionalProperties": False,
            },
        },
    },
]


def _as_arguments(raw: object) -> dict:
    """模型可能把 arguments 给成 JSON 字符串或对象，统一成 dict。"""
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


async def library_stats(session: AsyncSession) -> dict:
    rows = (
        await session.execute(
            text(
                "SELECT type, COUNT(*) AS count FROM resources "
                "WHERE status = 'active' GROUP BY type ORDER BY type"
            )
        )
    ).all()
    by_type = {str(row[0]): int(row[1]) for row in rows}
    return {"total": sum(by_type.values()), "by_type": by_type}


async def recent_resources(session: AsyncSession, limit: int = RECENT_DEFAULT_LIMIT) -> dict:
    safe_limit = max(1, min(int(limit), RECENT_MAX_LIMIT))
    rows = (
        await session.execute(
            text(
                "SELECT title, type FROM resources WHERE status = 'active' "
                "ORDER BY created_at DESC, id DESC LIMIT :limit"
            ),
            {"limit": safe_limit},
        )
    ).all()
    return {"items": [{"title": str(row[0]), "type": str(row[1])} for row in rows]}


async def execute_tool(session: AsyncSession, name: str, arguments: object = None) -> str:
    """执行本地工具并返回 JSON 字符串；未知工具/参数错误都返回错误体。"""
    try:
        if name == LIBRARY_STATS:
            payload = await library_stats(session)
        elif name == RECENT_RESOURCES:
            raw_limit = _as_arguments(arguments).get("limit", RECENT_DEFAULT_LIMIT)
            try:
                limit = int(raw_limit)
            except (TypeError, ValueError):
                limit = RECENT_DEFAULT_LIMIT
            payload = await recent_resources(session, limit)
        else:
            payload = {"error": f"未知工具: {name}"}
    except Exception as exc:  # noqa: BLE001 - 工具失败要作为结果回给模型
        payload = {"error": f"工具执行失败: {type(exc).__name__}"}
    return json.dumps(payload, ensure_ascii=False)
