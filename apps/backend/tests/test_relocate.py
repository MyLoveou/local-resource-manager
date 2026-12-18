"""数据目录迁移：复制、路径改写、目标校验、失败清理。"""

from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.settings.application import relocate as relocate_module
from app.settings.application.errors import SettingsError
from app.settings.application.relocate import relocate_data, relocation_status
from app.shared.db.migrations import migrate
from app.shared.db.db import get_session_factory
from app.shared.runtime_paths import set_library_root
from app.shared.config import settings
from app.main import app


def _make_source(root: Path) -> Path:
    data = root / "data"
    data.mkdir()
    package = data / "library" / "image" / "1"
    package.mkdir(parents=True)
    primary = package / "primary.jpg"
    primary.write_bytes(b"x" * 2048)
    db = data / "library.db"
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    try:
        migrate(conn)
        conn.execute("INSERT INTO resources (id, type, title) VALUES (1, 'image', 'demo')")
        conn.execute(
            "INSERT INTO files (id, resource_id, path) VALUES (1, 1, ?)",
            (str(primary),),
        )
        conn.execute(
            "INSERT INTO settings (key, value) VALUES ('system.settings', ?)",
            (
                json.dumps(
                    {
                        "db_path": str(db),
                        "library_path": str(data / "library"),
                        "log_dir": str(data / "logs"),
                        "download_dir": str(data / "downloads"),
                    }
                ),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    (data / "prompt-library.json").write_text("{}", encoding="utf-8")
    downloads = data / "downloads"
    downloads.mkdir()
    (downloads / "manual.txt").write_text("x", encoding="utf-8")
    return data


class RelocateTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.source = _make_source(self.root)
        set_library_root(None)

    def tearDown(self) -> None:
        set_library_root(None)
        self._tmp.cleanup()

    def test_relocate_copies_and_rewrites_paths(self) -> None:
        target = self.root / "moved"
        result = relocate_data(self.source / "library.db", target)
        self.assertEqual(result["data_root"], str(target))
        self.assertTrue((target / "library.db").is_file())
        self.assertTrue((target / "library/image/1/primary.jpg").is_file())
        self.assertTrue((target / "downloads/manual.txt").is_file())
        self.assertTrue((target / "prompt-library.json").is_file())
        self.assertGreater(int(result["copied_bytes"]), 0)
        conn = sqlite3.connect(target / "library.db")
        try:
            path = conn.execute("SELECT path FROM files WHERE id = 1").fetchone()[0]
            raw = conn.execute(
                "SELECT value FROM settings WHERE key = 'system.settings'"
            ).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(path, str(target / "library/image/1/primary.jpg"))
        data = json.loads(raw)
        self.assertEqual(data["db_path"], str(target / "library.db"))
        self.assertEqual(data["library_path"], str(target / "library"))
        self.assertEqual(data["log_dir"], str(target / "logs"))
        self.assertEqual(data["download_dir"], str(target / "downloads"))
        self.assertEqual(relocation_status()["phase"], "done")

    def test_rewrites_vector_source_paths(self) -> None:
        target = self.root / "moved"
        conn = sqlite3.connect(self.source / "library.db")
        try:
            conn.execute(
                "INSERT INTO ai_vectors (resource_id, model_id, dim, vector, source_path)"
                " VALUES (1, 'm', 2, x'00', ?)",
                (str(self.source / "library" / "image" / "1" / "primary.jpg"),),
            )
            conn.commit()
        finally:
            conn.close()
        relocate_data(self.source / "library.db", target)
        conn = sqlite3.connect(target / "library.db")
        try:
            source = conn.execute("SELECT source_path FROM ai_vectors").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(source, str(target / "library/image/1/primary.jpg"))

    def test_relocate_copies_secrets_key(self) -> None:
        key = bytes(range(32))
        (self.source / ".secrets.key").write_bytes(key)
        target = self.root / "moved"
        relocate_data(self.source / "library.db", target)
        copied = target / ".secrets.key"
        self.assertTrue(copied.is_file())
        self.assertEqual(copied.read_bytes(), key)

    def test_rejects_non_empty_target(self) -> None:
        target = self.root / "busy"
        target.mkdir()
        (target / "keep.txt").write_text("x", encoding="utf-8")
        with self.assertRaises(SettingsError):
            relocate_data(self.source / "library.db", target)
        self.assertTrue((target / "keep.txt").exists())

    def test_rejects_target_inside_source(self) -> None:
        with self.assertRaises(SettingsError):
            relocate_data(self.source / "library.db", self.source / "sub")

    def test_rejects_active_tasks(self) -> None:
        conn = sqlite3.connect(self.source / "library.db")
        try:
            conn.execute(
                "INSERT INTO tasks (id, kind, title, state, created_at)"
                " VALUES ('t1', 'import', 'demo', 'running', datetime('now'))"
            )
            conn.commit()
        finally:
            conn.close()
        with self.assertRaises(SettingsError):
            relocate_data(self.source / "library.db", self.root / "moved")

    def test_rejects_active_ai_without_shared_task(self) -> None:
        db = self.source / "library.db"
        conn = sqlite3.connect(db)
        try:
            conn.execute(
                "INSERT INTO ai_jobs (id, kind, status, created_at, updated_at) "
                "VALUES ('ocr-1', 'ocr', 'running', datetime('now'), datetime('now'))"
            )
            conn.commit()
        finally:
            conn.close()
        target = self.root / "moved"
        with self.assertRaises(SettingsError) as raised:
            relocate_data(db, target)
        self.assertEqual(raised.exception.status_code, 409)
        self.assertFalse(target.exists())

    def test_http_handoff_keeps_the_source_read_only_until_abandoned(self) -> None:
        with patch.object(settings, 'db_path', self.root / 'previous.db'):
            get_session_factory()
        with patch.multiple(settings, db_path=self.source / "library.db", watch_dirs={},
                            token="", auto_index=False, auto_ocr=False,
                            ollama_auto_start=False), TestClient(app) as client:
            result = client.post("/settings/relocate", json={"targetDir": str(self.root / "moved")})
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(client.get("/library/resources/1").status_code, 200)
            self.assertEqual(client.patch("/library/resources/1", json={"title": "blocked"}).status_code, 409)
            response = client.post("/settings/relocate/release", json={
                "releaseToken": result.json()["data"]["releaseToken"],
            })
            self.assertEqual(response.status_code, 204, response.text)
            self.assertEqual(client.patch("/library/resources/1", json={"title": "source"}).status_code, 200)

    def test_failure_cleans_target_and_keeps_source(self) -> None:
        target = self.root / "moved"
        with patch.object(relocate_module, "_copy_database", side_effect=OSError("boom")):
            with self.assertRaises(SettingsError):
                relocate_data(self.source / "library.db", target)
        self.assertFalse(target.exists())
        self.assertTrue((self.source / "library/image/1/primary.jpg").is_file())
        self.assertEqual(relocation_status()["phase"], "error")
