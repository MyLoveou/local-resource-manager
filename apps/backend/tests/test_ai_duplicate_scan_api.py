"""AI 近重复扫描 API：响应结构、相同图成组、阈值内外与空库。

- 走真实 HTTP 路由 `POST /ai/duplicates/scan`（TestClient），只构造 SQLite 资源行与真实小图，
  不 patch 扫描实现，验证的是路由 + 仓储 SQL + dHash 的端到端行为。
- 当前实现没有「最大扫描数量」限制，用例直接构造 2–3 条资源即可覆盖。
- dHash 可以直接按位构造：9x8 灰度图逐行比较相邻像素、结果依次左移入位，
  所以某一位为 1 时让灰度 -1、为 0 时 +1，即可得到指定位模式（见 `_write_image`）。
"""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.shared.config import settings
from app.shared.db import db as db_module
from app.shared.db.migrations import migrate

ENDPOINT = "/ai/duplicates/scan"
DEFAULT_DISTANCE = 4  # 与 API 默认值一致
PREVIEW_PREFIX = "/library/resources/"


def _write_image(path: Path, bits: int) -> None:
    """写 9x8 灰度 PNG，使其 dHash 的 64 位值恰为 `bits`。"""
    image = Image.new("L", (9, 8))
    pixels: list[int] = []
    for row in range(8):
        level = 128
        pixels.append(level)
        for column in range(8):
            bit = (bits >> (63 - (row * 8 + column))) & 1
            level = level - 1 if bit else level + 1
            pixels.append(level)
    image.putdata(pixels)
    image.save(path)


class DuplicateScanApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self._tmpdir.name).resolve()
        self._previous_db = settings.db_path
        self._previous_token = settings.token
        settings.db_path = self.root / "duplicates.db"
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

    # ---- helpers ---------------------------------------------------------
    def _add_resource(self, title: str, path: Path) -> tuple[int, int]:
        """直接在临时库插入一条 image 资源 + 一个 primary 文件，返回 (resource_id, file_id)。"""
        conn = sqlite3.connect(settings.db_path)
        try:
            with conn:
                resource_id = conn.execute(
                    "INSERT INTO resources (type, title, status) VALUES ('image', ?, 'active')",
                    (title,),
                ).lastrowid
                file_id = conn.execute(
                    "INSERT INTO files (resource_id, path, role) VALUES (?, ?, 'primary')",
                    (resource_id, str(path)),
                ).lastrowid
        finally:
            conn.close()
        assert resource_id is not None and file_id is not None
        return int(resource_id), int(file_id)

    def _scan(self, *, distance: int | None = None) -> dict:
        params = {} if distance is None else {"distance": distance}
        response = TestClient(app).post(ENDPOINT, params=params)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["code"], 0)
        self.assertEqual(body["status"], "success")
        return body["data"]

    def _assert_item_structure(self, item: dict) -> None:
        for key in ("id", "title", "fileId", "distance", "preview"):
            self.assertIn(key, item)
        self.assertIsInstance(item["id"], int)
        self.assertIsInstance(item["title"], str)
        self.assertIsInstance(item["fileId"], int)
        self.assertIsInstance(item["distance"], int)
        self.assertTrue(item["preview"].startswith(PREVIEW_PREFIX))
        self.assertTrue(item["preview"].endswith("/content"))

    # ---- cases -----------------------------------------------------------
    def test_identical_images_group_together(self) -> None:
        source = self.root / "source.png"
        _write_image(source, 0x0000000000000000)
        duplicate = self.root / "duplicate.png"
        duplicate.write_bytes(source.read_bytes())
        later = self.root / "later.png"
        _write_image(later, 0xFFFFFFFFFFFFFFFF)
        missing = self.root / "missing.png"  # 不存在的文件计入 failed，不影响其它组

        first_id, _ = self._add_resource("第一张", source)
        second_id, _ = self._add_resource("重复的那张", duplicate)
        self._add_resource("无关图", later)
        self._add_resource("丢了文件", missing)

        data = self._scan()
        self.assertEqual(data["scanned"], 4)
        self.assertEqual(data["failed"], 1)
        self.assertEqual(len(data["groups"]), 1)

        group = data["groups"][0]
        self.assertEqual(len(group), 2)
        self.assertEqual({item["id"] for item in group}, {first_id, second_id})
        self.assertEqual({item["title"] for item in group}, {"第一张", "重复的那张"})
        for item in group:
            self._assert_item_structure(item)
            self.assertEqual(item["distance"], 0)

    def test_near_images_within_threshold_group_together(self) -> None:
        left = self.root / "left.png"
        right = self.root / "right.png"
        _write_image(left, 0x0000000000000000)
        _write_image(right, 0x0000000000000003)  # 汉明距离 2，小于默认阈值 4
        left_id, _ = self._add_resource("近A", left)
        right_id, _ = self._add_resource("近B", right)

        data = self._scan()
        self.assertEqual(data["scanned"], 2)
        self.assertEqual(data["failed"], 0)
        self.assertEqual(len(data["groups"]), 1)
        group = data["groups"][0]
        self.assertEqual({item["id"] for item in group}, {left_id, right_id})
        for item in group:
            self._assert_item_structure(item)
            self.assertEqual(item["distance"], 2)

    def test_images_beyond_threshold_not_grouped(self) -> None:
        left = self.root / "dark.png"
        right = self.root / "light.png"
        _write_image(left, 0x0000000000000000)
        _write_image(right, 0xFFFFFFFFFFFFFFFF)  # 汉明距离 64，远超默认阈值
        self._add_resource("全零", left)
        self._add_resource("全一", right)

        data = self._scan()
        self.assertEqual(data["scanned"], 2)
        self.assertEqual(data["failed"], 0)
        self.assertEqual(data["groups"], [])

    def test_distance_query_narrows_threshold(self) -> None:
        left = self.root / "near-a.png"
        right = self.root / "near-b.png"
        _write_image(left, 0x0000000000000000)
        _write_image(right, 0x0000000000000003)  # 距离 2：默认 4 下成组，distance=1 下不成组
        self._add_resource("近A", left)
        self._add_resource("近B", right)

        data = self._scan(distance=1)
        self.assertEqual(data["scanned"], 2)
        self.assertEqual(data["groups"], [])

    def test_empty_library_returns_empty_result(self) -> None:
        data = self._scan()
        self.assertEqual(data["scanned"], 0)
        self.assertEqual(data["failed"], 0)
        self.assertEqual(data["groups"], [])


if __name__ == "__main__":
    unittest.main()
