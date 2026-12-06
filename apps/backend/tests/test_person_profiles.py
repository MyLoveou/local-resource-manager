"""扮演者资料：空资料、保存后读取、404、链接 JSON 往返。"""

from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.library.api import person_profiles
from app.main import app
from app.shared.config import settings
from app.shared.db import db as db_module
from app.shared.db.migrations import migrate

_PROFILE_PATH = "/library/persons/{person_id}/profile"


def _ensure_profile_router_mounted() -> None:
    """router.py 由主流程统一挂载；测试独立运行时先补挂，已挂载则跳过。"""
    paths = {getattr(route, "path", None) for route in app.routes}
    if _PROFILE_PATH not in paths:
        app.include_router(person_profiles.router, prefix="/library")


class PersonProfileTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self._previous_db = settings.db_path
        self._previous_token = settings.token
        settings.db_path = Path(self._tmpdir.name).resolve() / "person_profiles.db"
        settings.token = ""
        db_module._engine = None
        db_module._async_session_factory = None
        conn = db_module.connect(settings.db_path)
        try:
            migrate(conn)
        finally:
            conn.close()
        _ensure_profile_router_mounted()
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

    def _person(self, name: str = "Coser A") -> int:
        return self._insert("INSERT INTO persons (name) VALUES (?)", (name,))

    def test_empty_profile_returns_blank_fields(self) -> None:
        person_id = self._person()
        response = self.client.get(f"/library/persons/{person_id}/profile")
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()["data"]
        self.assertEqual(body["personId"], person_id)
        self.assertEqual(body["bio"], "")
        self.assertEqual(body["avatarUrl"], "")
        self.assertEqual(body["links"], [])
        self.assertIsNone(body["updatedAt"])

    def test_save_then_read_profile(self) -> None:
        person_id = self._person()
        saved = self.client.put(
            f"/library/persons/{person_id}/profile",
            json={
                "bio": " 扮演者简介 ",
                "avatar_url": "https://example.com/avatar.png",
                "links": ["https://a.example", " ", "https://b.example"],
            },
        )
        self.assertEqual(saved.status_code, 200, saved.text)
        body = saved.json()["data"]
        self.assertEqual(
            set(body), {"personId", "bio", "avatarUrl", "links", "updatedAt"}
        )
        self.assertEqual(body["personId"], person_id)
        self.assertEqual(body["bio"], "扮演者简介")
        self.assertEqual(body["avatarUrl"], "https://example.com/avatar.png")
        self.assertEqual(body["links"], ["https://a.example", "https://b.example"])
        self.assertTrue(body["updatedAt"])

        loaded = self.client.get(f"/library/persons/{person_id}/profile").json()["data"]
        self.assertEqual(loaded, body)

        # 第二次 PUT 走 upsert，旧字段被整体覆盖。
        updated = self.client.put(
            f"/library/persons/{person_id}/profile",
            json={"bio": "新简介", "avatar_url": "", "links": []},
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        updated_body = updated.json()["data"]
        self.assertEqual(updated_body["bio"], "新简介")
        self.assertEqual(updated_body["avatarUrl"], "")
        self.assertEqual(updated_body["links"], [])
        self.assertEqual(
            self.client.get(f"/library/persons/{person_id}/profile").json()["data"]["bio"],
            "新简介",
        )

    def test_missing_person_returns_404(self) -> None:
        missing = 999999
        got = self.client.get(f"/library/persons/{missing}/profile")
        self.assertEqual(got.status_code, 404)
        self.assertEqual(got.json()["message"], "person not found")
        put = self.client.put(
            f"/library/persons/{missing}/profile", json={"bio": "x"}
        )
        self.assertEqual(put.status_code, 404)
        self.assertEqual(put.json()["message"], "person not found")

    def test_links_are_stored_as_json_and_round_trip(self) -> None:
        person_id = self._person("Coser B")
        links = ["https://例子.example/a?x=1", "https://b.example"]
        saved = self.client.put(
            f"/library/persons/{person_id}/profile",
            json={"bio": "", "avatar_url": "", "links": links},
        )
        self.assertEqual(saved.status_code, 200, saved.text)

        conn = sqlite3.connect(settings.db_path)
        try:
            row = conn.execute(
                "SELECT links, updated_at FROM person_profiles WHERE person_id = ?",
                (person_id,),
            ).fetchone()
        finally:
            conn.close()
        self.assertIsNotNone(row)
        self.assertEqual(json.loads(row[0]), links)
        self.assertEqual(saved.json()["data"]["updatedAt"], row[1])
        self.assertEqual(
            self.client.get(f"/library/persons/{person_id}/profile").json()["data"]["links"],
            links,
        )


if __name__ == "__main__":
    unittest.main()
