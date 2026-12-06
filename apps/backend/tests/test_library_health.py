"""库健康报告：只读聚合的计数与样本。"""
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

ENDPOINT = "/library/health/report"


class LibraryHealthReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self._tmpdir.name).resolve()
        self._previous_db = settings.db_path
        self._previous_token = settings.token
        settings.db_path = self.root / "health.db"
        settings.token = ""
        db_module._engine = None
        db_module._async_session_factory = None
        conn = db_module.connect(settings.db_path)
        try:
            migrate(conn)
        finally:
            conn.close()

    def tearDown(self) -> None:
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

    def _report(self, type_: str | None = None) -> dict:
        params = {} if type_ is None else {"type": type_}
        client = TestClient(app)
        try:
            response = client.get(ENDPOINT, params=params)
        finally:
            client.close()
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["code"], 0)
        return body["data"]

    def test_reports_missing_files_covers_episodes_scrape_and_categories(self) -> None:
        # 缺文件：status=lost，仍计入总数之外的问题计数
        self._insert(
            "INSERT INTO resources (type,title,status) VALUES ('image','gone','lost')"
        )
        # 完全健康的一集动画：封面、季集、刮削来源、分类、资源分类关系
        healthy = self._insert(
            "INSERT INTO resources (type,title,status,cover_path,scraped_source) "
            "VALUES ('anime','healthy','active','/c.jpg','bangumi:1')"
        )
        season = self._insert(
            "INSERT INTO seasons (resource_id,season_number) VALUES (?,1)", (healthy,)
        )
        self._insert(
            "INSERT INTO episodes (season_id,file_id,episode_number) VALUES (?,?,1)",
            (
                season,
                self._insert(
                    "INSERT INTO files (resource_id,path) VALUES (?, '/e.mkv')", (healthy,)
                ),
            ),
        )
        category = self._insert(
            "INSERT INTO categories (type,name) VALUES ('anime','动画')"
        )
        self._insert(
            "INSERT INTO resource_categories (resource_id,category_id) VALUES (?,?)",
            (healthy, category),
        )
        # 问题动画：无封面、无集、未刮削、无分类
        self._insert("INSERT INTO resources (type,title,status) VALUES ('anime','broken','active')")

        report = self._report()
        self.assertEqual(report["total"], 2)
        by_key = {check["key"]: check for check in report["checks"]}
        self.assertEqual(by_key["missingFiles"]["count"], 1)
        self.assertEqual(by_key["noCover"]["count"], 1)
        self.assertEqual(by_key["noEpisodes"]["count"], 1)
        self.assertEqual(by_key["unscraped"]["count"], 1)
        self.assertEqual(by_key["noCategory"]["count"], 1)
        self.assertEqual(by_key["noCover"]["samples"][0]["title"], "broken")

        anime = self._report("anime")
        self.assertEqual(anime["total"], 2)
        self.assertEqual({c["key"]: c["count"] for c in anime["checks"]}["missingFiles"], 0)

    def test_empty_library_returns_zero_counts(self) -> None:
        report = self._report()
        self.assertEqual(report["total"], 0)
        self.assertEqual([check["count"] for check in report["checks"]], [0, 0, 0, 0, 0])
