"""库健康批量修复：dry_run / 封面 / 刮削 / 问题清单。"""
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

_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000a4944415478da63000100000500010d0a2db40000000049454e44ae426082"
)


class HealthFixTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self._tmpdir.name).resolve()
        self._previous_db = settings.db_path
        self._previous_token = settings.token
        settings.db_path = self.root / "health.db"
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

    def tearDown(self) -> None:
        settings.db_path = self._previous_db
        settings.token = self._previous_token
        db_module._engine = None
        db_module._async_session_factory = None
        set_library_root(None)
        self._tmpdir.cleanup()

    # ---- 夹具 ----
    def _insert(self, sql: str, params: tuple = ()) -> int:
        conn = sqlite3.connect(settings.db_path)
        try:
            with conn:
                cursor = conn.execute(sql, params)
                return int(cursor.lastrowid)
        finally:
            conn.close()

    def _scalar(self, sql: str, params: tuple = ()):
        conn = sqlite3.connect(settings.db_path)
        try:
            row = conn.execute(sql, params).fetchone()
            return None if row is None else row[0]
        finally:
            conn.close()

    def _request(self, method: str, url: str, **kwargs) -> dict:
        client = TestClient(app)
        try:
            response = client.request(method, url, **kwargs)
        finally:
            client.close()
        return {"status": response.status_code, "body": response.json()}

    def _png(self, name: str) -> Path:
        path = self.root / "assets" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(_PNG)
        return path

    def _video(self, title: str, *, cover: str | None = None, scraped: str | None = None) -> int:
        return self._insert(
            "INSERT INTO resources (type,title,status,cover_path,scraped_source) "
            "VALUES ('video',?, 'active', ?, ?)",
            (title, cover, scraped),
        )

    def _file(self, resource_id: int, path: Path | str, role: str = "primary") -> None:
        self._insert(
            "INSERT INTO files (resource_id,path,role) VALUES (?,?,?)",
            (resource_id, str(path), role),
        )

    # ---- dry_run ----
    def test_dry_run_only_plans_without_writing(self) -> None:
        cover_id = self._video("需要封面")
        self._file(cover_id, self._png("plan.png"), role="page")
        scrape_id = self._video("需要刮削")
        self._file(scrape_id, self.root / "movie.mkv")

        cover = self._request(
            "post", "/library/health/fix", json={"key": "noCover", "dryRun": True}
        )
        self.assertEqual(cover["status"], 200)
        data = cover["body"]["data"]
        self.assertEqual((data["fixed"], data["skipped"], data["failed"]), (0, 0, 0))
        self.assertEqual([item["status"] for item in data["items"]], ["planned"])
        self.assertEqual(data["items"][0]["resourceId"], cover_id)
        self.assertIsNone(
            self._scalar("SELECT cover_path FROM resources WHERE id=?", (cover_id,))
        )
        self.assertEqual(
            self._scalar("SELECT COUNT(*) FROM files WHERE role='cover'"), 0
        )

        scrape = self._request(
            "post", "/library/health/fix", json={"key": "unscraped", "dry_run": True}
        )
        scrape_data = scrape["body"]["data"]
        self.assertEqual((scrape_data["fixed"], scrape_data["skipped"]), (0, 0))
        self.assertTrue(scrape_data["items"])
        self.assertEqual(
            {item["status"] for item in scrape_data["items"]}, {"planned"}
        )
        self.assertEqual(
            self._scalar("SELECT COUNT(*) FROM scrape_jobs WHERE resource_id=?", (scrape_id,)),
            0,
        )

    # ---- 封面 ----
    def test_missing_cover_uses_first_available_image_and_honors_ids(self) -> None:
        first = self._video("第一个")
        self._file(first, self._png("first.png"), role="page")
        second = self._video("第二个")
        self._file(second, self._png("second.png"), role="page")

        result = self._request(
            "post",
            "/library/health/fix",
            json={"key": "missing_cover", "resourceIds": [first]},
        )
        self.assertEqual(result["status"], 200)
        data = result["body"]["data"]
        self.assertEqual(data["fixed"], 1)
        self.assertEqual([item["resourceId"] for item in data["items"]], [first])
        self.assertEqual(data["items"][0]["status"], "fixed")

        cover_path = self._scalar("SELECT cover_path FROM resources WHERE id=?", (first,))
        self.assertTrue(cover_path)
        self.assertIsNone(
            self._scalar("SELECT cover_path FROM resources WHERE id=?", (second,))
        )
        self.assertEqual(
            self._scalar(
                "SELECT COUNT(*) FROM files WHERE resource_id=? AND role='cover'", (first,)
            ),
            1,
        )
        cover_file = Path(
            self._scalar(
                "SELECT path FROM files WHERE resource_id=? AND role='cover'", (first,)
            )
        )
        self.assertTrue(cover_file.is_file())

        detail = self._request("get", f"/library/resources/{first}")["body"]["data"]
        self.assertTrue(detail["coverPath"])
        self.assertIn("cover", [file["role"] for file in detail["files"]])

    def test_missing_cover_uses_poster_already_inside_package(self) -> None:
        rid = self._video("包内海报")
        package = self.root / "library" / "video" / str(rid)
        package.mkdir(parents=True)
        # 包目录里已有 cover.jpg 但没有 files 行 / cover_path：复制自身会踩 SameFileError
        (package / "cover.jpg").write_bytes(_PNG)

        result = self._request("post", "/library/health/fix", json={"key": "noCover"})
        data = result["body"]["data"]
        self.assertEqual(data["fixed"], 1)
        self.assertEqual(data["items"][0]["status"], "fixed")
        cover_path = Path(
            self._scalar("SELECT path FROM files WHERE resource_id=? AND role='cover'", (rid,))
        )
        self.assertEqual(cover_path.parent, package)
        self.assertTrue(cover_path.is_file())

    def test_missing_cover_skips_resource_without_any_image(self) -> None:
        bare = self._video("没有图")
        self._file(bare, self.root / "missing.mkv")

        result = self._request("post", "/library/health/fix", json={"key": "no_cover"})
        data = result["body"]["data"]
        self.assertEqual((data["fixed"], data["skipped"], data["failed"]), (0, 1, 0))
        self.assertEqual(data["items"][0]["status"], "skipped")
        self.assertIn("未找到", data["items"][0]["message"])
        self.assertIsNone(
            self._scalar("SELECT cover_path FROM resources WHERE id=?", (bare,))
        )

    # ---- 刮削 ----
    def test_unscraped_creates_then_reuses_scrape_job(self) -> None:
        rid = self._video("未刮削", scraped=None)
        self._file(rid, self.root / "ep.mkv")

        first = self._request("post", "/library/health/fix", json={"key": "unscraped"})
        self.assertEqual(first["status"], 200)
        self.assertEqual(first["body"]["data"]["fixed"], 1)
        self.assertEqual(first["body"]["data"]["items"][0]["status"], "fixed")
        self.assertEqual(
            self._scalar("SELECT COUNT(*) FROM scrape_jobs WHERE resource_id=?", (rid,)), 1
        )
        self.assertEqual(
            self._scalar("SELECT status FROM scrape_jobs WHERE resource_id=?", (rid,)),
            "queued",
        )

        again = self._request("post", "/library/health/fix", json={"key": "unscraped"})
        self.assertEqual(again["body"]["data"]["fixed"], 1)
        self.assertEqual(
            self._scalar("SELECT COUNT(*) FROM scrape_jobs WHERE resource_id=?", (rid,)), 1
        )

    # ---- 问题清单 ----
    def test_issues_returns_resources_with_reason_and_path(self) -> None:
        covered = self._video("缺封面")
        lost = self._insert(
            "INSERT INTO resources (type,title,status) VALUES ('image','丢失的图','lost')"
        )
        self._file(lost, "/gone/missing.jpg")

        cover_issue = self._request("get", "/library/health/issues/noCover")
        self.assertEqual(cover_issue["status"], 200)
        items = cover_issue["body"]["data"]
        self.assertEqual([item["id"] for item in items], [covered])
        self.assertEqual(items[0]["title"], "缺封面")
        self.assertEqual(items[0]["type"], "video")
        self.assertIn("reason", items[0])
        self.assertIn("path", items[0])

        lost_issue = self._request("get", "/library/health/issues/missingFiles")
        lost_items = lost_issue["body"]["data"]
        self.assertEqual([item["id"] for item in lost_items], [lost])
        self.assertEqual(lost_items[0]["path"], "/gone/missing.jpg")
        self.assertIn("丢失", lost_items[0]["reason"])

        unscraped = self._request("get", "/library/health/issues/unscraped")
        self.assertEqual([item["id"] for item in unscraped["body"]["data"]], [covered])

        limited = self._request("get", "/library/health/issues/unscraped?limit=1")
        self.assertEqual(len(limited["body"]["data"]), 1)

    # ---- 缺文件只报告 ----
    def test_missing_file_fix_reports_without_deleting(self) -> None:
        lost = self._insert(
            "INSERT INTO resources (type,title,status) VALUES ('video','丢了','lost')"
        )
        result = self._request("post", "/library/health/fix", json={"key": "missing_file"})
        data = result["body"]["data"]
        self.assertEqual((data["fixed"], data["skipped"], data["failed"]), (0, 1, 0))
        self.assertEqual(data["items"][0]["status"], "skipped")
        self.assertIn("人工", data["items"][0]["message"])
        self.assertEqual(
            self._scalar("SELECT status FROM resources WHERE id=?", (lost,)), "lost"
        )

    # ---- 错误 ----
    def test_unknown_key_returns_422(self) -> None:
        bad_fix = self._request("post", "/library/health/fix", json={"key": "nope"})
        self.assertEqual(bad_fix["status"], 422)
        self.assertEqual(bad_fix["body"]["code"], 422)

        bad_issues = self._request("get", "/library/health/issues/nope")
        self.assertEqual(bad_issues["status"], 422)


if __name__ == "__main__":
    unittest.main()
