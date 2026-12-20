"""auto_index 水位：库没变化时不再每 30s 全量 join + 逐图 stat/sha256。

- `scan_needed` 首次返回 True，标记后签名未变返回 False；
- 新增/删除文件或 AI 结果变化后重新返回 True；
- 超过兜底周期强制 True；
- `_auto_index_tick` 第二次在库未变时不再调用"昂贵扫描器"（has_pending_vectors / pending_ocr）；
- 有任务在跑时不推进水位（否则任务期间导入的图片永远进不了索引）。
"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.ai.application.scan_state import (
    library_signature,
    load_scan_state,
    mark_scanned,
    scan_needed,
)
from app.shared.db.migrations import migrate


class ScanStateTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        db_path = self.root / "t.db"
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{db_path.as_posix()}")

        @event.listens_for(self.engine.sync_engine, "connect")
        def _on_connect(dbapi_conn, _record) -> None:
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _add_image(self, resource_id: int, size: int = 10) -> None:
        async with self.factory() as session:
            await session.execute(
                text(
                    "INSERT INTO resources (id, type, title, status) "
                    "VALUES (:id, 'image', 't', 'active')"
                ),
                {"id": resource_id},
            )
            await session.execute(
                text(
                    "INSERT INTO files (resource_id, path, role, size) "
                    "VALUES (:id, :path, 'primary', :size)"
                ),
                {
                    "id": resource_id,
                    "path": str(self.root / f"{resource_id}.jpg"),
                    "size": size,
                },
            )
            await session.commit()

    async def test_first_scan_then_skip_until_library_changes(self) -> None:
        async with self.factory() as session:
            needed, signature = await scan_needed(session, max_age=1800)
            self.assertTrue(needed)
            await mark_scanned(session, signature)
            self.assertFalse((await scan_needed(session, max_age=1800))[0])
            # 再次读回水位以便确认落库
            stored, scanned_at = await load_scan_state(session)
            self.assertEqual(stored, signature)
            self.assertGreater(scanned_at, 0)

        await self._add_image(7, size=123)
        async with self.factory() as session:
            needed, new_signature = await scan_needed(session, max_age=1800)
            self.assertTrue(needed)
            self.assertNotEqual(new_signature, signature)

    async def test_ai_result_change_invalidates_signature(self) -> None:
        async with self.factory() as session:
            _, signature = await scan_needed(session, max_age=1800)
            await mark_scanned(session, signature)
            self.assertFalse((await scan_needed(session, max_age=1800))[0])

        await self._add_image(1)
        async with self.factory() as session:
            await session.execute(
                text(
                    "INSERT INTO image_ai_results (resource_id, capability, status) "
                    "VALUES (1, 'vector', 'done')"
                )
            )
            await session.commit()
        async with self.factory() as session:
            self.assertTrue((await scan_needed(session, max_age=1800))[0])

    async def test_force_rescan_after_max_age(self) -> None:
        async with self.factory() as session:
            _, signature = await scan_needed(session, max_age=1800)
            await mark_scanned(session, signature, now=1000.0)
            self.assertFalse((await scan_needed(session, now=1000.0 + 60, max_age=1800))[0])
            self.assertTrue(
                (await scan_needed(session, now=1000.0 + 1800, max_age=1800))[0]
            )

    async def test_tick_does_not_rehash_when_library_unchanged(self) -> None:
        import app.main as backend_main

        calls: list[str] = []

        async def fake_has_pending(session) -> bool:
            calls.append("vector_scan")
            return False

        async def fake_pending_ocr(session) -> list[int]:
            calls.append("ocr_scan")
            return []

        with patch.object(backend_main, "has_pending_vectors", fake_has_pending), patch.object(
            backend_main, "pending_ocr", fake_pending_ocr
        ), patch.object(backend_main, "is_installed", lambda: True), patch.object(
            backend_main.settings, "auto_index", True
        ), patch.object(
            backend_main.settings, "auto_ocr", True
        ), patch.object(
            backend_main, "scan_needed", backend_main.scan_needed
        ):
            async with self.factory() as session:
                self.assertTrue(await backend_main._auto_index_tick(session))
            self.assertEqual(calls, ["vector_scan", "ocr_scan"])

            # 第二次：库没变，不应再碰昂贵扫描器
            async with self.factory() as session:
                self.assertFalse(await backend_main._auto_index_tick(session))
            self.assertEqual(calls, ["vector_scan", "ocr_scan"])

    async def test_active_job_does_not_advance_watermark(self) -> None:
        import app.main as backend_main

        calls: list[str] = []

        async def fake_has_pending(session) -> bool:
            calls.append("vector_scan")
            return False

        with patch.object(backend_main, "has_pending_vectors", fake_has_pending), patch.object(
            backend_main, "pending_ocr", lambda session: fake_ocr()
        ), patch("app.main.jobs.has_active", return_value=True):
            async with self.factory() as session:
                self.assertFalse(await backend_main._auto_index_tick(session))
        self.assertEqual(calls, [])
        async with self.factory() as session:
            self.assertTrue((await scan_needed(session, max_age=1800))[0])

    async def test_signature_is_stable_across_sessions(self) -> None:
        await self._add_image(1)
        async with self.factory() as session:
            first = await library_signature(session)
        async with self.factory() as session:
            second = await library_signature(session)
        self.assertEqual(first, second)


async def fake_ocr() -> list[int]:
    return []


if __name__ == "__main__":
    unittest.main()
