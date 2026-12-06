"""AI 助手 API：对话历史、工具调用（离线 MockTransport）与流式输出。"""

from __future__ import annotations

import asyncio
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.ai.api.router import router as ai_router
from app.ai.application import assistant_llm
from app.shared.db.db import get_session
from app.shared.db.migrations import migrate

CONFIG = {
    "provider": "openai-compatible",
    "base_url": "http://mock.local/v1",
    "model": "mock-model",
    "api_key": "",
}

RESOURCES = [
    ("image", "图一", "active", "2026-12-01 10:00:00"),
    ("image", "图二", "active", "2026-12-02 10:00:00"),
    ("video", "视频一", "active", "2026-12-03 10:00:00"),
    ("image", "已删除", "trashed", "2026-12-05 10:00:00"),
]


def _tool_call(call_id: str, name: str, arguments: str) -> dict:
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": arguments}}


def _openai_text(content: str | None, tool_calls: list[dict] | None = None) -> dict:
    message: dict = {"role": "assistant", "content": content}
    if tool_calls:
        message["tool_calls"] = tool_calls
    return {"choices": [{"message": message}]}


class AssistantApiHttpTests(unittest.TestCase):
    """最小 FastAPI app + MockTransport：全部本地工具与流式路径都不依赖外网。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        db_path = Path(self._tmp.name).resolve() / "assistant.db"
        connection = sqlite3.connect(db_path)
        connection.row_factory = sqlite3.Row
        try:
            migrate(connection)
        finally:
            connection.close()
        # NullPool：TestClient 在自己的事件循环里建/关连接，避免跨循环复用连接池。
        self.engine = create_async_engine(
            f"sqlite+aiosqlite:///{db_path.as_posix()}", poolclass=NullPool
        )

        @event.listens_for(self.engine.sync_engine, "connect")
        def _on_connect(dbapi_conn, _record) -> None:
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        asyncio.run(self._seed())
        app = FastAPI()
        app.include_router(ai_router, prefix="/ai")

        async def _session_override():
            async with self.factory() as session:
                yield session

        app.dependency_overrides[get_session] = _session_override
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    async def _seed(self) -> None:
        async with self.factory() as session:
            await session.execute(
                text(
                    "INSERT INTO ai_preferences (key, value, updated_at) "
                    "VALUES ('assistant_config', :value, datetime('now'))"
                ),
                {"value": json.dumps(CONFIG)},
            )
            for resource_type, title, status, created_at in RESOURCES:
                await session.execute(
                    text(
                        "INSERT INTO resources (type, title, status, created_at, updated_at) "
                        "VALUES (:type, :title, :status, :created_at, :created_at)"
                    ),
                    {
                        "type": resource_type,
                        "title": title,
                        "status": status,
                        "created_at": created_at,
                    },
                )
            await session.commit()

    def test_settings_endpoints_still_mounted(self) -> None:
        got = self.client.get("/ai/assistant/settings")
        self.assertEqual(got.status_code, 200)
        self.assertEqual(got.json()["provider"], "openai-compatible")
        self.assertEqual(got.json()["baseUrl"], "http://mock.local/v1")

        put = self.client.put(
            "/ai/assistant/settings",
            json={
                "provider": "openai-compatible",
                "base_url": "http://mock.local/v1",
                "model": "new-model",
                "api_key": "k",
            },
        )
        self.assertEqual(put.status_code, 200)
        self.assertEqual(put.json()["model"], "new-model")

    def test_history_saved_listed_and_cleared(self) -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=_openai_text("你好，我可以帮你整理资源。"))

        with patch.object(assistant_llm, "TRANSPORT", httpx.MockTransport(handler)):
            response = self.client.post(
                "/ai/assistant/chat", json={"messages": [{"role": "user", "content": "你好"}]}
            )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["fallback"])

        history = self.client.get("/ai/assistant/history", params={"limit": 50})
        self.assertEqual(history.status_code, 200)
        rows = history.json()
        self.assertEqual([row["role"] for row in rows], ["user", "assistant"])
        self.assertEqual(rows[0]["content"], "你好")
        self.assertEqual(rows[1]["content"], "你好，我可以帮你整理资源。")
        self.assertIn("createdAt", rows[0])

        cleared = self.client.delete("/ai/assistant/history")
        self.assertEqual(cleared.status_code, 200)
        self.assertEqual(cleared.json(), {"deleted": 2})
        self.assertEqual(self.client.get("/ai/assistant/history").json(), [])

    def test_tool_calls_query_library_and_second_request(self) -> None:
        requests: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            payload = json.loads(request.content)
            requests.append(payload)
            if len(requests) == 1:
                return httpx.Response(
                    200,
                    json=_openai_text(
                        None,
                        [
                            _tool_call("call_stats", "library_stats", "{}"),
                            _tool_call("call_recent", "recent_resources", '{"limit": 2}'),
                        ],
                    ),
                )
            return httpx.Response(200, json=_openai_text("活跃资源共 3 个。"))

        with patch.object(assistant_llm, "TRANSPORT", httpx.MockTransport(handler)):
            response = self.client.post(
                "/ai/assistant/chat",
                json={"messages": [{"role": "user", "content": "库里有哪些资源"}]},
            )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertFalse(body["fallback"])
        self.assertEqual(body["reply"], "活跃资源共 3 个。")
        self.assertEqual(body["provider"], "openai-compatible")

        self.assertEqual(len(requests), 2)
        self.assertIn("tools", requests[0])
        second_messages = requests[1]["messages"]
        tool_messages = [message for message in second_messages if message["role"] == "tool"]
        self.assertEqual(
            [message["tool_call_id"] for message in tool_messages],
            ["call_stats", "call_recent"],
        )
        stats = json.loads(tool_messages[0]["content"])
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["by_type"], {"image": 2, "video": 1})
        recent = json.loads(tool_messages[1]["content"])
        self.assertEqual([item["title"] for item in recent["items"]], ["视频一", "图二"])

        history = self.client.get("/ai/assistant/history").json()
        self.assertEqual(
            [row["content"] for row in history], ["库里有哪些资源", "活跃资源共 3 个。"]
        )

    def test_ollama_tools_rejected_falls_back_to_plain_reply(self) -> None:
        saved = self.client.put(
            "/ai/assistant/settings",
            json={
                "provider": "ollama",
                "base_url": "http://mock.local",
                "model": "mock-ollama",
                "api_key": "",
            },
        )
        self.assertEqual(saved.status_code, 200)
        requests: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            payload = json.loads(request.content)
            requests.append(payload)
            if "tools" in payload:
                return httpx.Response(400, json={"error": "does not support tools"})
            return httpx.Response(200, json={"message": {"role": "assistant", "content": "普通回复"}})

        with patch.object(assistant_llm, "TRANSPORT", httpx.MockTransport(handler)):
            response = self.client.post(
                "/ai/assistant/chat", json={"messages": [{"role": "user", "content": "hi"}]}
            )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertFalse(body["fallback"])
        self.assertEqual(body["reply"], "普通回复")
        self.assertEqual(len(requests), 2)
        self.assertIn("tools", requests[0])
        self.assertNotIn("tools", requests[1])

    def test_stream_returns_sse_with_done(self) -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=_openai_text("这是流式回复，可以分块显示。"))

        with patch.object(assistant_llm, "TRANSPORT", httpx.MockTransport(handler)):
            response = self.client.post(
                "/ai/assistant/stream",
                json={"messages": [{"role": "user", "content": "怎么导入"}]},
            )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers["content-type"].startswith("text/event-stream"))
        body = response.text
        self.assertIn('data: {"delta"', body)
        self.assertTrue(body.endswith("data: [DONE]\n\n"))

        streamed = "".join(
            json.loads(line[len("data: ") :])["delta"]
            for line in body.splitlines()
            if line.startswith("data: {")
        )
        self.assertEqual(streamed, "这是流式回复，可以分块显示。")
        history = self.client.get("/ai/assistant/history").json()
        self.assertEqual(history[-1]["content"], streamed)


if __name__ == "__main__":
    unittest.main()
