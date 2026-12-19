"""设置应用 · 对外 KV 读写端口。

其他模块的 `application` 层读写 settings KV 时只允许经由本模块的 application
层（`app.settings.application.kv`），不得直接 import `settings.infrastructure`
（F13 / 架构审查 H3）。底层存储仍由 `SettingsRepository` 负责。
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.settings.infrastructure.settings_repo import SettingsRepository


async def get_json(session: AsyncSession, key: str) -> dict[str, Any]:
    return await SettingsRepository(session).get_json(key)


async def put_json(session: AsyncSession, key: str, value: dict[str, Any]) -> None:
    await SettingsRepository(session).put_json(key, value)
