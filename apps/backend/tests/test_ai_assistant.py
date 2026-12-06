"""AI 助手：配置持久化、模型回复与离线兜底。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.ai.application.assistant import load_config, reply, save_config
from app.ai.application.assistant_history import list_history, save_exchange
from app.shared.db.migrations import migrate


class AssistantTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name).resolve() / "library.db"
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        try:
            migrate(connection)
        finally:
            connection.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self.tmp.cleanup()

    async def test_settings_round_trip(self) -> None:
        async with self.factory() as session:
            saved = await save_config(
                session,
                {"provider": "openai-compatible", "base_url": "http://127.0.0.1:1234/v1", "model": "local", "api_key": "k"},
            )
            self.assertEqual(saved["provider"], "openai-compatible")
            loaded = await load_config(session)
            self.assertEqual(loaded["base_url"], "http://127.0.0.1:1234/v1")
            self.assertEqual(loaded["model"], "local")

    async def test_chat_falls_back_when_model_is_unavailable(self) -> None:
        async with self.factory() as session:
            with patch("app.ai.application.assistant._call", return_value=None):
                text, fallback, _ = await reply(session, [{"role": "user", "content": "怎么导入"}])
        self.assertTrue(fallback)
        self.assertIn("导入", text)

    async def test_chat_returns_model_text(self) -> None:
        async with self.factory() as session:
            with patch("app.ai.application.assistant._call", return_value="这是模型回复"):
                text, fallback, _ = await reply(session, [{"role": "user", "content": "hi"}])
        self.assertFalse(fallback)
        self.assertEqual(text, "这是模型回复")

    async def test_history_keeps_latest_200_messages(self) -> None:
        async with self.factory() as session:
            # 先批量写满 204 轮，让裁剪逻辑一次性面对 410 行，避免 205 次提交拖慢测试。
            await session.execute(
                text(
                    "INSERT INTO assistant_messages (role, content, created_at) "
                    "VALUES (:role, :content, datetime('now'))"
                ),
                [
                    {"role": "user" if index % 2 == 0 else "assistant", "content": content}
                    for index, content in enumerate(
                        message for pair in range(204) for message in (f"u{pair}", f"a{pair}")
                    )
                ],
            )
            await session.commit()
            await save_exchange(session, "u204", "a204")
            history = await list_history(session, 200)
            count = (
                await session.execute(text("SELECT COUNT(*) FROM assistant_messages"))
            ).scalar_one()
        self.assertEqual(count, 200)
        self.assertEqual(history[0]["content"], "u105")
        self.assertEqual(history[-1]["content"], "a204")
