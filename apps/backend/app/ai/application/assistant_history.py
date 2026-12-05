"""AI 助手对话历史：保存一轮问答、按时间读取、清空。

- 存储走迁移 0066 的 `assistant_messages`，只保留 user/assistant 两类消息。
- 每次写入后裁剪到最近 `MAX_MESSAGES` 条，防止设置页聊天无限增长。
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

MAX_MESSAGES = 200
DEFAULT_HISTORY_LIMIT = 50


async def save_exchange(session: AsyncSession, user_message: str, assistant_message: str) -> None:
    """保存一轮 user + assistant 消息；空用户消息（如只有系统提示）跳过 user。"""
    rows: list[tuple[str, str]] = []
    if user_message and user_message.strip():
        rows.append(("user", user_message))
    if assistant_message:
        rows.append(("assistant", assistant_message))
    if not rows:
        return
    for role, content in rows:
        await session.execute(
            text(
                "INSERT INTO assistant_messages (role, content, created_at) "
                "VALUES (:role, :content, datetime('now'))"
            ),
            {"role": role, "content": content},
        )
    await session.execute(
        text(
            "DELETE FROM assistant_messages WHERE id NOT IN ("
            "SELECT id FROM assistant_messages ORDER BY id DESC LIMIT :limit)"
        ),
        {"limit": MAX_MESSAGES},
    )
    await session.commit()


async def list_history(session: AsyncSession, limit: int = DEFAULT_HISTORY_LIMIT) -> list[dict]:
    """读取最近 `limit` 条消息，按时间正序返回（最旧在前，方便直接渲染聊天窗）。"""
    rows = (
        await session.execute(
            text(
                "SELECT id, role, content, created_at FROM assistant_messages "
                "ORDER BY id DESC LIMIT :limit"
            ),
            {"limit": limit},
        )
    ).all()
    return [
        {"id": int(row[0]), "role": str(row[1]), "content": str(row[2]), "created_at": str(row[3])}
        for row in reversed(rows)
    ]


async def clear_history(session: AsyncSession) -> int:
    """清空全部历史，返回删除条数。"""
    result = await session.execute(text("DELETE FROM assistant_messages"))
    await session.commit()
    return int(result.rowcount or 0)
