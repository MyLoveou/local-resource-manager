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
SEARCH_LIBRARY = "search_library"
RESOURCE_DETAIL = "resource_detail"
ADD_RESOURCE_TAGS = "add_resource_tags"
SET_RESOURCE_RATING = "set_resource_rating"
RECENT_DEFAULT_LIMIT = 5
RECENT_MAX_LIMIT = 50
SEARCH_DEFAULT_LIMIT = 10
SEARCH_MAX_LIMIT = 20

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
    {
        "type": "function",
        "function": {
            "name": SEARCH_LIBRARY,
            "description": "按标题搜索 active 资源，可选按资源类型过滤。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "标题包含的关键词。"},
                    "type": {"type": "string", "description": "资源类型，如 image/video/anime。"},
                    "limit": {
                        "type": "integer",
                        "description": "返回条数，默认 10，最大 20。",
                        "minimum": 1,
                        "maximum": SEARCH_MAX_LIMIT,
                    },
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": RESOURCE_DETAIL,
            "description": "按资源 id 返回标题、类型、年份、简介、标签与文件数。",
            "parameters": {
                "type": "object",
                "properties": {
                    "resource_id": {"type": "integer", "description": "资源 id。"}
                },
                "required": ["resource_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": ADD_RESOURCE_TAGS,
            "description": "Add tags to an active resource. Creates missing tags.",
            "parameters": {
                "type": "object",
                "properties": {
                    "resource_id": {"type": "integer", "description": "Resource id."},
                    "tags": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": 1,
                        "maxItems": 20,
                        "description": "Tag names to add.",
                    },
                },
                "required": ["resource_id", "tags"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": SET_RESOURCE_RATING,
            "description": "Set the rating (0-10) of an active resource.",
            "parameters": {
                "type": "object",
                "properties": {
                    "resource_id": {"type": "integer", "description": "Resource id."},
                    "rating": {
                        "type": "number",
                        "minimum": 0,
                        "maximum": 10,
                        "description": "Rating from 0 to 10.",
                    },
                },
                "required": ["resource_id", "rating"],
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


async def search_library(
    session: AsyncSession, query: str, resource_type: str | None = None, limit: int = SEARCH_DEFAULT_LIMIT
) -> dict:
    keyword = str(query or "").strip()
    if not keyword:
        return {"items": [], "error": "query 不能为空"}
    safe_limit = max(1, min(int(limit), SEARCH_MAX_LIMIT))
    conditions = ["status = 'active'", "title LIKE :keyword"]
    params: dict[str, object] = {"keyword": f"%{keyword}%", "limit": safe_limit}
    if resource_type:
        conditions.append("type = :type")
        params["type"] = str(resource_type)
    rows = (
        await session.execute(
            text(
                "SELECT id, title, type FROM resources WHERE "
                + " AND ".join(conditions)
                + " ORDER BY updated_at DESC, id DESC LIMIT :limit"
            ),
            params,
        )
    ).all()
    return {
        "items": [
            {"id": int(row[0]), "title": str(row[1]), "type": str(row[2])} for row in rows
        ]
    }


async def resource_detail(session: AsyncSession, resource_id: int) -> dict:
    try:
        rid = int(resource_id)
    except (TypeError, ValueError):
        return {"error": "resource_id 必须是整数"}
    row = (
        await session.execute(
            text(
                "SELECT id, title, type, synopsis, updated_at FROM resources "
                "WHERE id = :id AND status = 'active'"
            ),
            {"id": rid},
        )
    ).first()
    if row is None:
        return {"error": f"资源不存在: {rid}"}
    tags = (
        await session.execute(
            text(
                "SELECT t.name FROM resource_tags rt JOIN tags t ON t.id = rt.tag_id "
                "WHERE rt.resource_id = :id ORDER BY t.name"
            ),
            {"id": rid},
        )
    ).scalars().all()
    file_count = (
        await session.execute(
            text("SELECT COUNT(*) FROM files WHERE resource_id = :id"), {"id": rid}
        )
    ).scalar_one()
    return {
        "id": int(row[0]),
        "title": str(row[1]),
        "type": str(row[2]),
        "synopsis": row[3],
        "tags": [str(name) for name in tags],
        "file_count": int(file_count),
        "updated_at": row[4],
    }


async def add_resource_tags(session: AsyncSession, resource_id: int, tags: object) -> dict:
    try:
        rid = int(resource_id)
    except (TypeError, ValueError):
        return {"error": "resource_id must be an integer"}
    if not isinstance(tags, list) or not tags:
        return {"error": "tags must be a non-empty list"}
    names = [str(item).strip() for item in tags if str(item).strip()]
    if not names:
        return {"error": "tags must be a non-empty list"}
    exists = (
        await session.execute(
            text("SELECT 1 FROM resources WHERE id = :id AND status = 'active'"), {"id": rid}
        )
    ).first()
    if exists is None:
        return {"error": f"resource not found: {rid}"}
    added: list[str] = []
    for name in names[:20]:
        await session.execute(text("INSERT OR IGNORE INTO tags (name) VALUES (:name)"), {"name": name})
        row = (
            await session.execute(text("SELECT id FROM tags WHERE name = :name"), {"name": name})
        ).first()
        if row is None:
            continue
        await session.execute(
            text(
                "INSERT OR IGNORE INTO resource_tags (resource_id, tag_id) "
                "VALUES (:rid, :tid)"
            ),
            {"rid": rid, "tid": int(row[0])},
        )
        added.append(name)
    await session.commit()
    return {"resource_id": rid, "added": added}


async def set_resource_rating(session: AsyncSession, resource_id: int, rating: object) -> dict:
    try:
        rid = int(resource_id)
        value = float(rating)
    except (TypeError, ValueError):
        return {"error": "resource_id and rating must be numbers"}
    if value < 0 or value > 10:
        return {"error": "rating must be between 0 and 10"}
    result = await session.execute(
        text("UPDATE resources SET rating = :rating WHERE id = :id AND status = 'active'"),
        {"rating": value, "id": rid},
    )
    await session.commit()
    if result.rowcount == 0:
        return {"error": f"resource not found: {rid}"}
    return {"resource_id": rid, "rating": value}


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
        elif name == SEARCH_LIBRARY:
            args = _as_arguments(arguments)
            payload = await search_library(
                session,
                str(args.get("query", "")),
                str(args.get("type") or "") or None,
                int(args.get("limit", SEARCH_DEFAULT_LIMIT) or SEARCH_DEFAULT_LIMIT),
            )
        elif name == RESOURCE_DETAIL:
            payload = await resource_detail(session, _as_arguments(arguments).get("resource_id", 0))
        elif name == ADD_RESOURCE_TAGS:
            args = _as_arguments(arguments)
            payload = await add_resource_tags(
                session, args.get("resource_id", 0), args.get("tags", [])
            )
        elif name == SET_RESOURCE_RATING:
            args = _as_arguments(arguments)
            payload = await set_resource_rating(
                session, args.get("resource_id", 0), args.get("rating", 0)
            )
        else:
            payload = {"error": f"未知工具: {name}"}
    except Exception as exc:  # noqa: BLE001 - 工具失败要作为结果回给模型
        payload = {"error": f"工具执行失败: {type(exc).__name__}"}
    return json.dumps(payload, ensure_ascii=False)
