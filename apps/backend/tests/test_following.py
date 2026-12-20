"""追更提醒：开始观看且有未看集的系列。"""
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


class FollowingTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self._previous_db = settings.db_path
        self._previous_token = settings.token
        settings.db_path = Path(self._tmpdir.name).resolve() / "following.db"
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
        db_module._engine = None
        db_module._async_session_factory = None
        self._tmpdir.cleanup()

    def _episode(self, rid: int, season: int, episode: int, completed: int | None) -> None:
        cur = self._conn.cursor()
        cur.execute(
            "INSERT INTO files (resource_id,path,role) VALUES (?,?, 'episode')",
            (rid, f"/tmp/e{rid}-{season}-{episode}.mp4"),
        )
        fid = cur.lastrowid
        cur.execute(
            "SELECT id FROM seasons WHERE resource_id=? AND season_number=?",
            (rid, season),
        )
        existing = cur.fetchone()
        if existing:
            sid = existing[0]
        else:
            cur.execute(
                "INSERT INTO seasons (resource_id,season_number,sort_index) VALUES (?,?,?)",
                (rid, season, season),
            )
            sid = cur.lastrowid
        cur.execute(
            "INSERT INTO episodes (season_id,file_id,episode_number,sort_index) VALUES (?,?,?,?)",
            (sid, fid, episode, episode),
        )
        if completed is not None:
            cur.execute(
                "INSERT INTO playback_progress (file_id,resource_id,position,duration,completed,updated_at) VALUES (?,?,?,?,?,?)",
                (fid, rid, 10.0, 100.0, completed, "2026-12-05T00:00:00+00:00"),
            )
        self._conn.commit()

    def test_lists_started_unfinished_series(self) -> None:
        cur = self._conn.cursor()
        cur.execute("INSERT INTO resources (type,title,status) VALUES ('anime','未看完','active')")
        unfinished = cur.lastrowid
        cur.execute("INSERT INTO resources (type,title,status) VALUES ('anime','没开始','active')")
        untouched = cur.lastrowid
        cur.execute("INSERT INTO resources (type,title,status) VALUES ('anime','看完了','active')")
        finished = cur.lastrowid
        self._conn.commit()
        self._episode(unfinished, 1, 1, completed=1)
        self._episode(unfinished, 1, 2, completed=0)
        self._episode(untouched, 1, 1, completed=None)
        self._episode(finished, 1, 1, completed=1)
        body = self.client.get("/library/following").json()["data"]
        self.assertEqual([item["title"] for item in body["items"]], ["未看完"])
        item = body["items"][0]
        self.assertEqual((item["total"], item["watched"], item["remaining"]), (2, 1, 1))
        self.assertEqual(item["nextLabel"], "S01E02")


if __name__ == "__main__":
    unittest.main()
