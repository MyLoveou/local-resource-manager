"""标签词表：全库引用统计、按标签筛选、未使用词条删除与错误码。"""

from __future__ import annotations

import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.main import app
from app.shared.config import settings
from app.shared.db.db import connect, get_session
from app.shared.db.migrations import migrate


class TagVocabularyApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self._previous_db = settings.db_path
        self._previous_token = settings.token
        settings.db_path = Path(self._tmpdir.name).resolve() / "tags.db"
        settings.token = ""
        conn = connect(settings.db_path)
        try:
            migrate(conn)
        finally:
            conn.close()
        self.engine = create_async_engine(
            f"sqlite+aiosqlite:///{settings.db_path.as_posix()}", poolclass=NullPool
        )
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

        async def _session_override():
            async with self.factory() as session:
                yield session

        app.dependency_overrides[get_session] = _session_override
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()
        asyncio.run(self.engine.dispose())
        app.dependency_overrides.pop(get_session, None)
        settings.db_path = self._previous_db
        settings.token = self._previous_token
        self._tmpdir.cleanup()

    def _insert(self, sql: str, params: tuple = ()) -> int:
        conn = sqlite3.connect(settings.db_path)
        try:
            with conn:
                cursor = conn.execute(sql, params)
                return int(cursor.lastrowid)
        finally:
            conn.close()

    def _tag(self, name: str) -> int:
        return self._insert("INSERT INTO tags(name) VALUES (?)", (name,))

    def _resource(
        self,
        title: str,
        *,
        type_: str = "image",
        status: str = "active",
        private: int = 0,
    ) -> int:
        return self._insert(
            "INSERT INTO resources(type,title,status,private) VALUES (?,?,?,?)",
            (type_, title, status, private),
        )

    def _link(self, resource_id: int, tag_id: int) -> None:
        self._insert(
            "INSERT INTO resource_tags(resource_id,tag_id) VALUES (?,?)",
            (resource_id, tag_id),
        )

    def _stats(self) -> list[dict]:
        response = self.client.get("/library/tags/stats")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["data"]["items"]

    def test_stats_count_linked_resources_across_types_trash_and_privacy(self) -> None:
        used = self._tag("used")
        other = self._tag("other")
        unused = self._tag("unused")
        image = self._resource("active image")
        trashed = self._resource("trashed video", type_="video", status="trashed")
        private = self._resource("private audio", type_="audio", private=1)
        self._link(image, used)
        self._link(trashed, used)
        self._link(private, used)
        self._link(image, other)

        items = self._stats()
        self.assertEqual(
            items,
            [
                {"id": other, "name": "other", "usageCount": 1},
                {"id": unused, "name": "unused", "usageCount": 0},
                {"id": used, "name": "used", "usageCount": 3},
            ],
        )

    def test_resources_can_be_filtered_by_tag_id(self) -> None:
        wanted = self._tag("wanted")
        ignored = self._tag("ignored")
        image = self._resource("image")
        video = self._resource("video", type_="video")
        self._link(image, wanted)
        self._link(video, ignored)

        response = self.client.get("/library/resources", params={"tagIds": wanted})
        self.assertEqual(response.status_code, 200, response.text)
        items = response.json()["data"]["items"]
        self.assertEqual([item["id"] for item in items], [image])

    def test_delete_unused_tag_removes_vocabulary_and_returns_404_next_time(self) -> None:
        unused = self._tag("orphan")
        kept = self._tag("kept")
        resource = self._resource("keep me")
        self._link(resource, kept)

        response = self.client.delete(f"/library/tags/{unused}")
        self.assertEqual(response.status_code, 204, response.text)
        conn = sqlite3.connect(settings.db_path)
        try:
            self.assertIsNone(conn.execute("SELECT 1 FROM tags WHERE id=?", (unused,)).fetchone())
            self.assertIsNotNone(conn.execute("SELECT 1 FROM tags WHERE id=?", (kept,)).fetchone())
            self.assertEqual(
                conn.execute(
                    "SELECT count(*) FROM resource_tags WHERE tag_id=?", (kept,)
                ).fetchone()[0],
                1,
            )
        finally:
            conn.close()

        again = self.client.delete(f"/library/tags/{unused}")
        self.assertEqual(again.status_code, 404, again.text)
        self.assertEqual(again.json()["message"], "tag not found")

    def test_delete_in_use_tag_unlinks_resources_and_removes_tag(self) -> None:
        used = self._tag("busy")
        resource = self._resource("linked")
        self._link(resource, used)

        response = self.client.delete(f"/library/tags/{used}")
        self.assertEqual(response.status_code, 204, response.text)
        conn = sqlite3.connect(settings.db_path)
        try:
            self.assertIsNone(conn.execute("SELECT 1 FROM tags WHERE id=?", (used,)).fetchone())
            self.assertEqual(
                conn.execute(
                    "SELECT count(*) FROM resource_tags WHERE tag_id=?", (used,)
                ).fetchone()[0],
                0,
            )
            self.assertIsNotNone(conn.execute("SELECT 1 FROM resources WHERE id=?", (resource,)).fetchone())
        finally:
            conn.close()
        # 资源本身不受影响；标签筛选已没有引用。
        filtered = self.client.get("/library/resources", params={"tagIds": used})
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(filtered.json()["data"]["items"], [])
        listed = self.client.get("/library/resources")
        self.assertEqual([item["id"] for item in listed.json()["data"]["items"]], [resource])


if __name__ == "__main__":
    unittest.main()
