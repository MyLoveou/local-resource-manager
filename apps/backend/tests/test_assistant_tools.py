"""AI 助手本地工具：搜索与资源详情。"""

from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.ai.application.assistant_tools import execute_tool
from app.shared.db.migrations import migrate


class AssistantToolsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        db_path = Path(self.tmp.name).resolve() / "library.db"
        connection = sqlite3.connect(db_path)
        try:
            migrate(connection)
        finally:
            connection.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.factory() as session:
            await session.execute(
                text(
                    "INSERT INTO resources (id, type, title, synopsis) "
                    "VALUES (1, 'video', '沙丘', '沙漠星球'), (2, 'anime', '沙丘动画', NULL), "
                    "(3, 'video', '沙丘（已删除）', NULL)"
                )
            )
            await session.execute(
                text("UPDATE resources SET status = 'trashed' WHERE id = 3")
            )
            await session.execute(text("INSERT INTO tags (id, name) VALUES (1, '科幻')"))
            await session.execute(
                text("INSERT INTO resource_tags (resource_id, tag_id) VALUES (1, 1)")
            )
            await session.execute(
                text(
                    "INSERT INTO files (resource_id, path, size, role) "
                    "VALUES (1, 'D:/media/dune.mp4', 100, 'primary')"
                )
            )
            await session.commit()

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self.tmp.cleanup()

    async def test_search_library_filters_by_title_and_type(self) -> None:
        async with self.factory() as session:
            payload = json.loads(
                await execute_tool(session, "search_library", {"query": "沙丘", "type": "video"})
            )
        self.assertEqual([item["id"] for item in payload["items"]], [1])

    async def test_search_library_requires_query(self) -> None:
        async with self.factory() as session:
            payload = json.loads(await execute_tool(session, "search_library", {}))
        self.assertEqual(payload["items"], [])
        self.assertIn("query", payload["error"])

    async def test_resource_detail_returns_tags_and_file_count(self) -> None:
        async with self.factory() as session:
            payload = json.loads(await execute_tool(session, "resource_detail", {"resource_id": 1}))
        self.assertEqual(payload["title"], "沙丘")
        self.assertEqual(payload["tags"], ["科幻"])
        self.assertEqual(payload["file_count"], 1)

    async def test_resource_detail_rejects_trashed_and_missing(self) -> None:
        async with self.factory() as session:
            trashed = json.loads(
                await execute_tool(session, "resource_detail", {"resource_id": 3})
            )
            missing = json.loads(
                await execute_tool(session, "resource_detail", {"resource_id": 999})
            )
        self.assertIn("不存在", trashed["error"])
        self.assertIn("不存在", missing["error"])


    async def test_add_resource_tags_and_set_rating(self) -> None:
        async with self.factory() as session:
            tags = json.loads(
                await execute_tool(
                    session, "add_resource_tags", {"resource_id": 1, "tags": ["classic"]}
                )
            )
            rating = json.loads(
                await execute_tool(session, "set_resource_rating", {"resource_id": 1, "rating": 8.5})
            )
            detail = json.loads(await execute_tool(session, "resource_detail", {"resource_id": 1}))
        self.assertEqual(tags["added"], ["classic"])
        self.assertEqual(rating["rating"], 8.5)
        self.assertIn("classic", detail["tags"])

    async def test_add_resource_tags_rejects_missing_resource(self) -> None:
        async with self.factory() as session:
            payload = json.loads(
                await execute_tool(session, "add_resource_tags", {"resource_id": 999, "tags": ["x"]})
            )
        self.assertIn("not found", payload["error"])


if __name__ == "__main__":
    unittest.main()
