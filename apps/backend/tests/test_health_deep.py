"""库健康深度：重复标题与打开目录的边界。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.scrape.application.providers import configure as configure_providers
from app.shared.config import settings
from app.shared.db import db as db_module
from app.shared.db.migrations import migrate
from app.shared.runtime_paths import set_library_root


class HealthDeepTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self._tmpdir.name).resolve()
        self._previous_db = settings.db_path
        self._previous_token = settings.token
        settings.db_path = self.root / "health-deep.db"
        settings.token = ""
        set_library_root(None)
        configure_providers(None)
        db_module._engine = None
        db_module._async_session_factory = None
        conn = db_module.connect(settings.db_path)
        try:
            migrate(conn)
        finally:
            conn.close()
        self.client = None

    def tearDown(self) -> None:
        settings.db_path = self._previous_db
        settings.token = self._previous_token
        db_module._engine = None
        db_module._async_session_factory = None
        set_library_root(None)
        self._tmpdir.cleanup()

    def _insert(self, sql: str, params: tuple = ()) -> int:
        conn = sqlite3.connect(settings.db_path)
        try:
            with conn:
                return int(conn.execute(sql, params).lastrowid)
        finally:
            conn.close()

    def test_duplicate_titles_and_open_folder(self) -> None:
        self._insert("INSERT INTO resources (type,title,status) VALUES ('video','同一部','active')")
        self._insert("INSERT INTO resources (type,title,status) VALUES ('video','同一部','active')")
        self._insert("INSERT INTO resources (type,title,status) VALUES ('video','别一部','active')")
        with TestClient(app) as client:
            response = client.get("/library/health/duplicates")
            opened = client.post(
                "/library/health/open-folder", json={"resource_id": 999999}
            )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        body = payload.get("data", payload)
        self.assertEqual(len(body), 1)
        self.assertEqual(body[0]["key"], "同一部")
        self.assertEqual(body[0]["count"], 2)
        self.assertEqual(len(body[0]["titles"]), 2)
        self.assertEqual(opened.status_code, 200)
        self.assertFalse(opened.json().get("data", opened.json())["opened"])
