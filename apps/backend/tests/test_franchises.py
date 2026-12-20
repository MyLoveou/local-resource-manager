"""通用系列（跨资源类型的作品系列）后端测试。"""
from __future__ import annotations

import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.shared.config import settings
from app.shared.db import db as db_module
from app.shared.db.migrations import migrate


class FranchiseApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self._previous_db = settings.db_path
        self._previous_token = settings.token
        settings.db_path = Path(self._tmpdir.name).resolve() / "franchises.db"
        settings.token = ""
        db_module._engine = None
        db_module._async_session_factory = None
        conn = db_module.connect(settings.db_path)
        try:
            migrate(conn)
        finally:
            conn.close()
        self.client = TestClient(app)
        self._conn = sqlite3.connect(settings.db_path)

    def tearDown(self) -> None:
        self.client.close()
        self._conn.close()
        settings.db_path = self._previous_db
        settings.token = self._previous_token
        engine = db_module._engine
        db_module._engine = None
        db_module._async_session_factory = None
        if engine is not None:
            asyncio.run(engine.dispose())
        self._tmpdir.cleanup()

    # ---------- helpers ----------

    def _resource(self, resource_type: str, title: str) -> int:
        cur = self._conn.cursor()
        cur.execute(
            "INSERT INTO resources (type,title,status) VALUES (?,?, 'active')",
            (resource_type, title),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def _thumbnail(self, resource_id: int) -> int:
        cur = self._conn.cursor()
        cur.execute(
            "INSERT INTO files (resource_id,path,role) VALUES (?,?, 'thumbnail')",
            (resource_id, f"/tmp/thumb-{resource_id}.jpg"),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def _create(self, name: str = "三部曲", description: str | None = None) -> int:
        payload: dict[str, object] = {"name": name}
        if description is not None:
            payload["description"] = description
        res = self.client.post("/library/franchises", json=payload)
        self.assertEqual(res.status_code, 201, res.text)
        return int(res.json()["data"]["id"])

    def _add(self, franchise_id: int, resource_id: int, note: str | None = None) -> dict:
        payload: dict[str, object] = {"resourceId": resource_id}
        if note is not None:
            payload["note"] = note
        res = self.client.post(f"/library/franchises/{franchise_id}/items", json=payload)
        self.assertEqual(res.status_code, 201, res.text)
        return res.json()["data"]

    def _detail(self, franchise_id: int) -> dict:
        res = self.client.get(f"/library/franchises/{franchise_id}")
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["data"]

    # ---------- tests ----------

    def test_create_and_list(self) -> None:
        franchise_id = self._create("黑客帝国", description="科幻三部曲")
        detail = self._detail(franchise_id)
        self.assertEqual(detail["name"], "黑客帝国")
        self.assertEqual(detail["description"], "科幻三部曲")
        self.assertEqual(detail["memberCount"], 0)
        self.assertEqual(detail["items"], [])
        body = self.client.get("/library/franchises").json()["data"]
        self.assertEqual(len(body["items"]), 1)
        self.assertEqual(body["items"][0]["id"], franchise_id)
        self.assertEqual(body["items"][0]["memberCount"], 0)

    def test_add_three_types_and_detail_order(self) -> None:
        franchise_id = self._create()
        movie = self._resource("movie", "第一部")
        novel = self._resource("novel", "小说版")
        game = self._resource("game", "游戏版")
        self._add(franchise_id, movie, note="首部曲")
        self._add(franchise_id, novel)
        self._add(franchise_id, game)
        detail = self._detail(franchise_id)
        self.assertEqual(detail["memberCount"], 3)
        self.assertEqual([item["resourceId"] for item in detail["items"]], [movie, novel, game])
        self.assertEqual([item["title"] for item in detail["items"]], ["第一部", "小说版", "游戏版"])
        self.assertEqual([item["type"] for item in detail["items"]], ["movie", "novel", "game"])
        self.assertEqual([item["position"] for item in detail["items"]], [0, 1, 2])
        self.assertEqual(detail["items"][0]["note"], "首部曲")
        listed = self.client.get("/library/franchises").json()["data"]["items"][0]
        self.assertEqual(listed["memberCount"], 3)

    def test_reorder_writes_positions(self) -> None:
        franchise_id = self._create()
        first = self._resource("movie", "A")
        second = self._resource("movie", "B")
        third = self._resource("movie", "C")
        for resource_id in (first, second, third):
            self._add(franchise_id, resource_id)
        res = self.client.patch(
            f"/library/franchises/{franchise_id}/items/order",
            json={"resourceIds": [third, first, second]},
        )
        self.assertEqual(res.status_code, 200, res.text)
        ordered = res.json()["data"]["items"]
        self.assertEqual([item["resourceId"] for item in ordered], [third, first, second])
        self.assertEqual([item["position"] for item in ordered], [0, 1, 2])
        detail = self._detail(franchise_id)
        self.assertEqual([item["resourceId"] for item in detail["items"]], [third, first, second])

    def test_duplicate_add_is_idempotent(self) -> None:
        franchise_id = self._create()
        resource_id = self._resource("movie", "唯一")
        self._add(franchise_id, resource_id, note="第一次")
        again = self._add(franchise_id, resource_id)
        self.assertEqual(again["resourceId"], resource_id)
        self.assertEqual(again["note"], "第一次")
        detail = self._detail(franchise_id)
        self.assertEqual(detail["memberCount"], 1)
        self.assertEqual(len(detail["items"]), 1)

    def test_remove_item(self) -> None:
        franchise_id = self._create()
        first = self._resource("movie", "A")
        second = self._resource("movie", "B")
        third = self._resource("movie", "C")
        for resource_id in (first, second, third):
            self._add(franchise_id, resource_id)
        res = self.client.delete(f"/library/franchises/{franchise_id}/items/{second}")
        self.assertEqual(res.status_code, 204, res.text)
        detail = self._detail(franchise_id)
        self.assertEqual([item["resourceId"] for item in detail["items"]], [first, third])
        self.assertEqual([item["position"] for item in detail["items"]], [0, 1])
        self.assertEqual(detail["memberCount"], 2)
        missing = self.client.delete(f"/library/franchises/{franchise_id}/items/{second}")
        self.assertEqual(missing.status_code, 404)

    def test_delete_franchise_cascades_items(self) -> None:
        franchise_id = self._create()
        resource_id = self._resource("movie", "A")
        self._add(franchise_id, resource_id)
        res = self.client.delete(f"/library/franchises/{franchise_id}")
        self.assertEqual(res.status_code, 204, res.text)
        self.assertEqual(self.client.get(f"/library/franchises/{franchise_id}").status_code, 404)
        cur = self._conn.execute(
            "SELECT COUNT(*) FROM franchise_items WHERE franchise_id=?", (franchise_id,)
        )
        self.assertEqual(int(cur.fetchone()[0]), 0)

    def test_cover_falls_back_to_first_member_thumbnail(self) -> None:
        franchise_id = self._create()
        resource_id = self._resource("movie", "有封面")
        file_id = self._thumbnail(resource_id)
        self._add(franchise_id, resource_id)
        detail = self._detail(franchise_id)
        expected = f"/library/resources/{resource_id}/files/{file_id}/content"
        self.assertEqual(detail["coverPath"], expected)
        self.assertEqual(detail["items"][0]["coverPath"], expected)
        listed = self.client.get("/library/franchises").json()["data"]["items"][0]
        self.assertEqual(listed["coverPath"], expected)

    def test_errors(self) -> None:
        blank = self.client.post("/library/franchises", json={"name": "   "})
        self.assertEqual(blank.status_code, 422)
        extra = self.client.post("/library/franchises", json={"name": "x", "bogus": 1})
        self.assertEqual(extra.status_code, 422)
        self.assertEqual(
            self.client.get("/library/franchises/9999").status_code,
            404,
        )
        self.assertEqual(
            self.client.patch("/library/franchises/9999", json={"name": "x"}).status_code,
            404,
        )
        franchise_id = self._create()
        missing_resource = self.client.post(
            f"/library/franchises/{franchise_id}/items", json={"resourceId": 9999}
        )
        self.assertEqual(missing_resource.status_code, 404)
        bad_order = self.client.patch(
            f"/library/franchises/{franchise_id}/items/order", json={"resourceIds": "not-a-list"}
        )
        self.assertEqual(bad_order.status_code, 422)


if __name__ == "__main__":
    unittest.main()
