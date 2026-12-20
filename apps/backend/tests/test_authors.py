"""作者聚合：计数、类型过滤、包含搜索与资料读写。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.shared.config import settings
from app.shared.db import db as db_module
from app.shared.db.migrations import migrate


class AuthorListTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self._previous_db = settings.db_path
        self._previous_token = settings.token
        settings.db_path = Path(self._tmpdir.name).resolve() / "authors.db"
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

    def _insert(self, title: str, author: str | None, type_: str = "image") -> None:
        conn = sqlite3.connect(settings.db_path)
        try:
            with conn:
                cursor = conn.execute(
                    "INSERT INTO resources (type,title,author,status) VALUES (?,?,?,'active')",
                    (type_, title, author),
                )
                if not author:
                    return
                # 作者页只读通用署名；这里按新模型写 creator + credit，不再依赖
                # resources.author 分组。
                if type_ == "audio":
                    conn.execute(
                        "INSERT INTO creators (name,source) VALUES (?, 'audio')", (author,)
                    )
                    creator_id = conn.execute(
                        "SELECT id FROM creators WHERE name=? AND source='audio' ORDER BY id DESC LIMIT 1",
                        (author,),
                    ).fetchone()[0]
                    role = "artist"
                else:
                    row = conn.execute(
                        "SELECT id FROM creators WHERE name=? AND source='author' ORDER BY id LIMIT 1",
                        (author,),
                    ).fetchone()
                    if row is None:
                        conn.execute(
                            "INSERT INTO creators (name,source) VALUES (?, 'author')", (author,)
                        )
                        creator_id = conn.execute(
                            "SELECT id FROM creators WHERE name=? AND source='author' ORDER BY id DESC LIMIT 1",
                            (author,),
                        ).fetchone()[0]
                    else:
                        creator_id = row[0]
                    role = "author"
                conn.execute(
                    "INSERT INTO resource_credits "
                    "(resource_id,creator_id,role,position,credit,source) "
                    "VALUES (?,?,?,0,?,'test')",
                    (cursor.lastrowid, creator_id, role, author),
                )
        finally:
            conn.close()

    def test_groups_counts_and_searches(self) -> None:
        self._insert("a1", "alice")
        self._insert("a2", "alice", "video")
        self._insert("b1", "bob")
        self._insert("none", None)
        body = self.client.get("/library/authors").json()["data"]
        authors = {item["name"]: item for item in body["authors"]}
        self.assertEqual(authors["alice"]["count"], 2)
        self.assertEqual(authors["alice"]["typeCount"], 2)
        self.assertEqual(authors["bob"]["count"], 1)
        self.assertNotIn("", authors)
        filtered = self.client.get("/library/authors", params={"type": "image"}).json()["data"]
        names = {item["name"]: item["count"] for item in filtered["authors"]}
        self.assertEqual(names, {"alice": 1, "bob": 1})
        searched = self.client.get("/library/authors", params={"q": "ali"}).json()["data"]
        self.assertEqual([item["name"] for item in searched["authors"]], ["alice"])

    def test_audio_artist_does_not_appear_on_author_page(self) -> None:
        self._insert("book", "same name")
        self._insert("song", "same name", "audio")
        self._insert("song2", "musician", "audio")
        authors = self.client.get("/library/authors").json()["data"]["authors"]
        self.assertEqual([item["name"] for item in authors], ["same name"])
        self.assertEqual(authors[0]["count"], 1)
        # 类型筛选来自 capability：audio 不支持 authorship 角色组，直接筛也返回空。
        audio = self.client.get("/library/authors", params={"type": "audio"}).json()["data"]
        self.assertEqual(audio["authors"], [])

    def test_author_profile_groups_works_by_type(self) -> None:
        self._insert("a1", "alice")
        self._insert("a2", "alice", "video")
        self._insert("b1", "bob")
        body = self.client.get("/library/authors/alice").json()["data"]
        self.assertEqual(body["name"], "alice")
        self.assertEqual(body["count"], 2)
        self.assertEqual(body["typeCount"], 2)
        groups = {group["type"]: [item["title"] for item in group["items"]] for group in body["groups"]}
        self.assertEqual(groups, {"image": ["a1"], "video": ["a2"]})
        missing = self.client.get("/library/authors/nobody")
        self.assertEqual(missing.status_code, 404)

    def test_author_profile_round_trip(self) -> None:
        self._insert("a1", "alice")
        empty = self.client.get("/library/authors/alice/profile").json()["data"]
        self.assertEqual(empty["bio"], "")
        self.assertEqual(empty["links"], [])

        saved = self.client.put(
            "/library/authors/alice/profile",
            json={"bio": "写作者", "avatar_url": "https://example.com/a.png", "links": ["https://a", " "]},
        )
        self.assertEqual(saved.status_code, 200, saved.text)
        body = saved.json()["data"]
        self.assertEqual(body["bio"], "写作者")
        self.assertEqual(body["avatarUrl"], "https://example.com/a.png")
        self.assertEqual(body["links"], ["https://a"])

        loaded = self.client.get("/library/authors/alice/profile").json()["data"]
        self.assertEqual(loaded["bio"], "写作者")
        self.assertTrue(loaded["updatedAt"])


if __name__ == "__main__":
    unittest.main()
