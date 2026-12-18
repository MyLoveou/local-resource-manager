"""游戏存档恢复、覆盖前备份与删除。"""

from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
import zipfile
from copy import copy
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.game_restore import _restore_archive, delete_game_save, restore_game_save
from app.library.api.game_saves import _zip_paths
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate


class GameRestoreTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        db = self.root / "t.db"
        conn = sqlite3.connect(db)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{db.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.saves = self.root / "saves"
        (self.saves / "slot1").mkdir(parents=True)
        self.save_file = self.saves / "slot1" / "save.dat"
        self.save_file.write_bytes(b"original")
        self.backups = self.root / "backups"
        self.backups.mkdir()
        async with self.factory() as session:
            resource = await ResourceRepository(session).create(
                Resource(
                    type=ResourceType.GAME,
                    title="测试游戏",
                    status=ResourceStatus.ACTIVE,
                    extra={"game": {"savePaths": [str(self.saves)]}},
                )
            )
            self.rid = int(resource.id)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _backup(self, name: str = "20261212-000000.zip") -> Path:
        target = self.backups / name
        _zip_paths([str(self.saves)], target, resource_id=self.rid)
        return target

    async def _restore(self, name: str) -> object:
        with patch(
            "app.library.api.game_restore._backup_dir",
            new=AsyncMock(return_value=self.backups),
        ):
            async with self.factory() as session:
                return await restore_game_save(self.rid, name, session)

    async def test_restore_roundtrip_and_pre_restore_backup(self) -> None:
        await self._backup()
        self.save_file.write_bytes(b"mutated")
        result = await self._restore("20261212-000000.zip")
        self.assertEqual(result.restored_files, 1)
        self.assertEqual(self.save_file.read_bytes(), b"original")
        self.assertIsNotNone(result.pre_restore_backup)
        pre = self.backups / result.pre_restore_backup
        self.assertTrue(pre.is_file())
        with zipfile.ZipFile(pre) as archive:
            member = next(
                name
                for name in archive.namelist()
                if name.endswith("save.dat")
            )
            self.assertEqual(archive.read(member), b"mutated")

    async def test_restore_rejects_path_traversal(self) -> None:
        target = self.backups / "evil.zip"
        with zipfile.ZipFile(target, "w") as archive:
            archive.writestr(
                "manifest.json",
                json.dumps(
                    {"paths": [{"index": 0, "kind": "dir", "path": str(self.saves)}]}
                ),
            )
            archive.writestr("0-saves/../../evil.txt", b"evil")
        with self.assertRaises(HTTPException) as ctx:
            await self._restore("evil.zip")
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertFalse((self.root.parent / "evil.txt").exists())

    async def test_restore_stream_limit_counts_actual_bytes(self) -> None:
        self.save_file.write_bytes(b"x" * 64)
        target = await self._backup("forged-declared-size.zip")
        original_infolist = zipfile.ZipFile.infolist
        original_open = zipfile.ZipFile.open
        actual_sizes: dict[str, int] = {}
        with zipfile.ZipFile(target) as archive:
            actual_sizes = {info.filename: info.file_size for info in archive.infolist()}

        def underreported_infolist(self) -> list[zipfile.ZipInfo]:
            result: list[zipfile.ZipInfo] = []
            for info in original_infolist(self):
                declared = copy(info)
                declared.file_size = 1
                result.append(declared)
            return result

        def open_with_full_stream(self, name, mode="r", pwd=None, *, force_zip64=False):
            if isinstance(name, zipfile.ZipInfo) and name.filename in actual_sizes:
                name.file_size = actual_sizes[name.filename]
            return original_open(self, name, mode, pwd, force_zip64=force_zip64)

        with (
            patch("app.library.api.game_restore._MAX_BYTES", 16),
            patch.object(zipfile.ZipFile, "infolist", underreported_infolist),
            patch.object(zipfile.ZipFile, "open", open_with_full_stream),
        ):
            with self.assertRaises(ValueError) as ctx:
                _restore_archive(target, [str(self.saves)])
        self.assertIn("超过", str(ctx.exception))

    async def test_restore_reports_pre_backup_failure(self) -> None:
        await self._backup()
        self.save_file.write_bytes(b"mutated")
        with patch(
            "app.library.api.game_restore._zip_paths",
            side_effect=OSError("磁盘已满"),
        ):
            with self.assertRaises(HTTPException) as ctx:
                await self._restore("20261212-000000.zip")
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertIn("覆盖前备份失败", str(ctx.exception.detail))
        self.assertEqual(self.save_file.read_bytes(), b"mutated")
        self.assertEqual(list(self.backups.glob("pre-restore-*.zip")), [])

    async def test_restore_rejects_running_game(self) -> None:
        await self._backup()
        with patch(
            "app.library.api.game_restore.has_active_session",
            new=AsyncMock(return_value=True),
        ):
            with patch(
                "app.library.api.game_restore._backup_dir",
                new=AsyncMock(return_value=self.backups),
            ):
                async with self.factory() as session:
                    with self.assertRaises(HTTPException) as ctx:
                        await restore_game_save(self.rid, "20261212-000000.zip", session)
        self.assertEqual(ctx.exception.status_code, 409)

    async def test_restore_missing_and_bad_archive(self) -> None:
        with self.assertRaises(HTTPException) as missing:
            await self._restore("nope.zip")
        self.assertEqual(missing.exception.status_code, 404)

        (self.backups / "bad.zip").write_bytes(b"not a zip")
        with self.assertRaises(HTTPException) as bad:
            await self._restore("bad.zip")
        self.assertEqual(bad.exception.status_code, 422)

    async def test_delete_backup(self) -> None:
        target = await self._backup()
        with patch(
            "app.library.api.game_restore._backup_dir",
            new=AsyncMock(return_value=self.backups),
        ):
            async with self.factory() as session:
                result = await delete_game_save(self.rid, target.name, session)
        self.assertTrue(result.deleted)
        self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
