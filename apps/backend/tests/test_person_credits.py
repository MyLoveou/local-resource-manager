"""扮演者详情：作品按类型分组并标注角色名。"""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.library.infrastructure.creator_backfill import backfill_creator_credits
from app.shared.config import settings
from app.shared.db import db as db_module
from app.shared.db.migrations import migrate


class PersonCreditsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self._previous_db = settings.db_path
        self._previous_token = settings.token
        settings.db_path = Path(self._tmpdir.name).resolve() / "credits.db"
        settings.token = ""
        db_module._engine = None
        db_module._async_session_factory = None
        conn = db_module.connect(settings.db_path)
        try:
            migrate(conn)
        finally:
            conn.close()
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()
        settings.db_path = self._previous_db
        settings.token = self._previous_token
        db_module._engine = None
        db_module._async_session_factory = None
        self._tmpdir.cleanup()

    def _insert(self, sql: str, params: tuple = ()) -> int:
        conn = sqlite3.connect(settings.db_path)
        try:
            with conn:
                cursor = conn.execute(sql, params)
                return int(cursor.lastrowid)
        finally:
            conn.close()

    def test_groups_credits_by_type_with_role(self) -> None:
        person = self._insert("INSERT INTO persons (name) VALUES ('Actor A')")
        image = self._insert(
            "INSERT INTO resources (type,title,status) VALUES ('image','Pic','active')"
        )
        video = self._insert(
            "INSERT INTO resources (type,title,status) VALUES ('video','Film','active')"
        )
        trashed = self._insert(
            "INSERT INTO resources (type,title,status) VALUES ('image','Old','trashed')"
        )
        self._insert(
            "INSERT INTO resource_persons (resource_id,person_id,role) VALUES (?,?,?)",
            (image, person, "Alice"),
        )
        self._insert(
            "INSERT INTO resource_persons (resource_id,person_id,role) VALUES (?,?,?)",
            (video, person, None),
        )
        self._insert(
            "INSERT INTO resource_persons (resource_id,person_id,role) VALUES (?,?,?)",
            (trashed, person, "Old role"),
        )
        # 旧数据启动回填：resource_persons → performers(creator) + credit。
        conn = sqlite3.connect(settings.db_path)
        try:
            backfill_creator_credits(conn)
        finally:
            conn.close()
        body = self.client.get(f"/library/persons/{person}/credits").json()["data"]
        self.assertEqual(body["name"], "Actor A")
        self.assertEqual(body["count"], 2)
        groups = {group["type"]: group["items"] for group in body["groups"]}
        self.assertEqual(groups["image"][0]["title"], "Pic")
        self.assertEqual(groups["image"][0]["role"], "Alice")
        self.assertIsNone(groups["video"][0]["role"])
        missing = self.client.get("/library/persons/999999/credits")
        self.assertEqual(missing.status_code, 404)


if __name__ == "__main__":
    unittest.main()
