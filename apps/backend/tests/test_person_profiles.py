"""扮演者资料：空资料、保存后读取、404、链接 JSON 往返。"""

from __future__ import annotations

import asyncio
import json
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

_PROFILE_PATH = "/library/persons/{person_id}/profile"


class PersonProfileTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self._previous_db = settings.db_path
        self._previous_token = settings.token
        settings.db_path = Path(self._tmpdir.name).resolve() / "person_profiles.db"
        settings.token = ""
        conn = connect(settings.db_path)
        try:
            migrate(conn)
        finally:
            conn.close()
        # 不用全局引擎：TestClient 每个请求跑在自己的事件循环里，池化连接会
        # 跨循环复用并在线程收尾时报 "Event loop is closed"（R4）。NullPool
        # 让连接随 session 关闭，tearDown 再 dispose 引擎。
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

    def test_profile_router_is_mounted_once_with_unique_operation_ids(self) -> None:
        """R5：挂载守卫过去用 app.routes 探测，在 FastAPI 0.141 的惰性 include 下恒 False。

        现在不再手工补挂，直接用主 app 的 OpenAPI：路径存在且 operationId 无重复，
        等于证明 router 只被 include 了一次。
        """
        paths = app.openapi()["paths"]
        self.assertIn(_PROFILE_PATH, paths)
        operation_ids = [
            operation["operationId"]
            for path_item in paths.values()
            for operation in path_item.values()
        ]
        self.assertEqual(len(operation_ids), len(set(operation_ids)))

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
