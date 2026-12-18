"""游戏扩展配置与存档备份接口。"""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.game_saves import (
    GameConfigIn,
    GameLaunch,
    _auto_backup,
    backup_game_saves,
    get_game_config,
    launch_game,
    list_game_saves,
    put_game_config,
)
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate


class GameSaveApiTests(unittest.IsolatedAsyncioTestCase):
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

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _game(self, extra: dict | None = None, type_: ResourceType = ResourceType.GAME) -> int:
        async with self.factory() as session:
            resource = await ResourceRepository(session).create(
                Resource(
                    type=type_,
                    title="测试游戏",
                    status=ResourceStatus.ACTIVE,
                    extra=extra or {},
                )
            )
            return int(resource.id)

    async def test_config_roundtrip_preserves_extra(self) -> None:
        rid = await self._game({"other": 1})
        save = self.root / "saves"
        save.mkdir()
        async with self.factory() as session:
            result = await put_game_config(
                rid,
                GameConfigIn(
                    save_paths=[str(save)],
                    launch_args="-windowed",
                    working_directory=str(self.root),
                    launches=[GameLaunch(label="默认", path=str(self.root / "game.exe"), args="-dx11")],
                    engine="renpy",
                    engine_label="Ren'Py",
                    auto_backup=True,
                ),
                session,
            )
            self.assertEqual(result.save_paths, [str(save)])
            self.assertEqual(result.launches[0].label, "默认")
            self.assertEqual(result.engine, "renpy")
            self.assertTrue(result.auto_backup)
            loaded = await get_game_config(rid, session)
            self.assertEqual(loaded.launch_args, "-windowed")
            self.assertEqual(loaded.engine, "renpy")
            self.assertTrue(loaded.auto_backup)
            resource = await ResourceRepository(session).get(rid)
            assert resource is not None
            self.assertEqual(resource.extra["other"], 1)
            self.assertEqual(resource.extra["game"]["engine"], "renpy")

    async def test_config_keeps_engine_when_patch_omits_it(self) -> None:
        rid = await self._game(
            {"game": {"engine": "kirikiri", "engineLabel": "KiriKiri"}}
        )
        async with self.factory() as session:
            result = await put_game_config(
                rid, GameConfigIn(save_paths=[str(self.root)]), session
            )
            self.assertEqual(result.engine, "kirikiri")
            self.assertEqual(result.engine_label, "KiriKiri")

    async def test_config_rejects_relative_save_path(self) -> None:
        rid = await self._game()
        async with self.factory() as session:
            with self.assertRaises(HTTPException) as ctx:
                await put_game_config(rid, GameConfigIn(save_paths=["saves"]), session)
            self.assertEqual(ctx.exception.status_code, 422)

    async def test_config_rejects_non_game(self) -> None:
        rid = await self._game(type_=ResourceType.IMAGE)
        async with self.factory() as session:
            with self.assertRaises(HTTPException) as ctx:
                await get_game_config(rid, session)
            self.assertEqual(ctx.exception.status_code, 422)

    async def test_backup_and_list(self) -> None:
        saves = self.root / "saves"
        (saves / "slot1").mkdir(parents=True)
        (saves / "slot1" / "save.dat").write_bytes(b"data")
        rid = await self._game({"game": {"savePaths": [str(saves)]}})
        directory = self.root / "backups"
        with patch(
            "app.library.api.game_saves._backup_dir",
            new=AsyncMock(return_value=directory),
        ):
            async with self.factory() as session:
                backup = await backup_game_saves(rid, session)
                self.assertGreater(backup.size, 0)
                self.assertTrue((directory / backup.name).exists())
                listing = await list_game_saves(rid, session)
                self.assertEqual(len(listing.items), 1)


    async def test_auto_backup_creates_archive(self) -> None:
        saves = self.root / "saves"
        saves.mkdir()
        (saves / "save.dat").write_bytes(b"data")
        rid = await self._game({"game": {"savePaths": [str(saves)], "autoBackup": True}})
        directory = self.root / "backups"
        with patch(
            "app.library.api.game_saves._backup_dir",
            new=AsyncMock(return_value=directory),
        ):
            async with self.factory() as session:
                config = await get_game_config(rid, session)
                name, error = await _auto_backup(session, rid, config)
                self.assertIsNotNone(name)
                self.assertIsNone(error)
                assert name is not None
                self.assertTrue((directory / name).exists())

    async def test_auto_backup_reports_without_paths(self) -> None:
        rid = await self._game({"game": {"autoBackup": True}})
        async with self.factory() as session:
            config = await get_game_config(rid, session)
            name, error = await _auto_backup(session, rid, config)
            self.assertIsNone(name)
            self.assertIsNotNone(error)
            assert error is not None
            self.assertIn("存档目录", error)

    async def test_auto_backup_reports_empty_directory(self) -> None:
        saves = self.root / "saves"
        saves.mkdir()
        rid = await self._game({"game": {"savePaths": [str(saves)], "autoBackup": True}})
        directory = self.root / "backups"
        with patch(
            "app.library.api.game_saves._backup_dir",
            new=AsyncMock(return_value=directory),
        ):
            async with self.factory() as session:
                config = await get_game_config(rid, session)
                name, error = await _auto_backup(session, rid, config)
        self.assertIsNone(name)
        self.assertIsNotNone(error)
        assert error is not None
        self.assertIn("没有可备份", error)
        self.assertEqual(list(directory.glob("*.zip")), [])

    async def test_auto_backup_reports_oserror(self) -> None:
        saves = self.root / "saves"
        saves.mkdir()
        (saves / "save.dat").write_bytes(b"data")
        rid = await self._game({"game": {"savePaths": [str(saves)], "autoBackup": True}})
        directory = self.root / "backups"
        with (
            patch(
                "app.library.api.game_saves._backup_dir",
                new=AsyncMock(return_value=directory),
            ),
            patch(
                "app.library.api.game_saves._zip_paths",
                side_effect=OSError("磁盘已满"),
            ),
        ):
            async with self.factory() as session:
                config = await get_game_config(rid, session)
                name, error = await _auto_backup(session, rid, config)
        self.assertIsNone(name)
        self.assertIsNotNone(error)
        assert error is not None
        self.assertIn("磁盘已满", error)
        self.assertEqual(list(directory.glob("*.zip")), [])

    async def test_auto_backup_prunes_only_old_auto_backups(self) -> None:
        saves = self.root / "saves"
        saves.mkdir()
        (saves / "save.dat").write_bytes(b"data")
        rid = await self._game({"game": {"savePaths": [str(saves)], "autoBackup": True}})
        directory = self.root / "backups"
        directory.mkdir()
        base_ns = 1_600_000_000_000_000_000
        old_auto = {
            "auto-0000.zip": 2,
            "auto-0001.zip": 1,
            "auto-0002.zip": 4,
            "auto-0003.zip": 3,
            "auto-0004.zip": 3,
        }
        for old_name, offset in old_auto.items():
            old_file = directory / old_name
            old_file.write_bytes(b"old")
            stamp = base_ns + offset * 1_000_000_000
            os.utime(old_file, ns=(stamp, stamp))
        manual = directory / "20260101-000000-000000.zip"
        manual.write_bytes(b"manual")
        pre_restore = directory / "pre-restore-20260101-000000-000000.zip"
        pre_restore.write_bytes(b"pre")
        newest_old_stamp = base_ns + 100 * 1_000_000_000
        for preserved in (manual, pre_restore):
            os.utime(preserved, ns=(newest_old_stamp, newest_old_stamp))
        with (
            patch(
                "app.library.api.game_saves._backup_dir",
                new=AsyncMock(return_value=directory),
            ),
            patch(
                "app.library.api.game_saves._auto_backup_keep",
                new=AsyncMock(return_value=3),
            ),
        ):
            async with self.factory() as session:
                config = await get_game_config(rid, session)
                name, error = await _auto_backup(session, rid, config)
        self.assertIsNotNone(name)
        self.assertIsNone(error)
        assert name is not None
        self.assertEqual(
            sorted(item.name for item in directory.glob("auto-*.zip")),
            sorted([name, "auto-0002.zip", "auto-0004.zip"]),
        )
        self.assertTrue(manual.exists())
        self.assertTrue(pre_restore.exists())

    async def test_backup_reports_unreadable_file(self) -> None:
        saves = self.root / "saves"
        saves.mkdir()
        (saves / "good.dat").write_bytes(b"good")
        (saves / "locked.dat").write_bytes(b"locked")
        rid = await self._game({"game": {"savePaths": [str(saves)]}})
        directory = self.root / "backups"
        original_write = zipfile.ZipFile.write

        def unreadable_write(self, filename, arcname=None, compress_type=None, compresslevel=None):
            if Path(filename).name == "locked.dat":
                raise PermissionError("拒绝访问")
            return original_write(self, filename, arcname, compress_type, compresslevel)

        with (
            patch(
                "app.library.api.game_saves._backup_dir",
                new=AsyncMock(return_value=directory),
            ),
            patch.object(zipfile.ZipFile, "write", unreadable_write),
        ):
            async with self.factory() as session:
                with self.assertRaises(HTTPException) as ctx:
                    await backup_game_saves(rid, session)
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertIn("locked.dat", str(ctx.exception.detail))
        self.assertIn("无法读取", str(ctx.exception.detail))
        self.assertEqual(list(directory.glob("*.zip")), [])

    async def test_launch_reports_backup_failure_and_still_starts(self) -> None:
        saves = self.root / "saves"
        saves.mkdir()
        (saves / "good.dat").write_bytes(b"good")
        (saves / "locked.dat").write_bytes(b"locked")
        exe = self.root / "game.exe"
        exe.write_bytes(b"")
        rid = await self._game(
            {
                "game": {
                    "savePaths": [str(saves)],
                    "autoBackup": True,
                    "launches": [{"label": "默认", "path": str(exe), "args": ""}],
                }
            }
        )
        directory = self.root / "backups"
        original_write = zipfile.ZipFile.write

        def unreadable_write(self, filename, arcname=None, compress_type=None, compresslevel=None):
            if Path(filename).name == "locked.dat":
                raise PermissionError("拒绝访问")
            return original_write(self, filename, arcname, compress_type, compresslevel)

        process = MagicMock(pid=4321)
        with (
            patch(
                "app.library.api.game_saves._backup_dir",
                new=AsyncMock(return_value=directory),
            ),
            patch.object(zipfile.ZipFile, "write", unreadable_write),
            patch("app.library.api.game_saves.subprocess.Popen", return_value=process) as popen,
            patch("app.library.api.game_saves.start_game", new=AsyncMock()) as started,
        ):
            async with self.factory() as session:
                result = await launch_game(rid, session)
        self.assertEqual(result.pid, 4321)
        self.assertIsNone(result.backup)
        self.assertIsNotNone(result.backup_error)
        assert result.backup_error is not None
        self.assertIn("locked.dat", result.backup_error)
        popen.assert_called_once()
        started.assert_awaited_once()
        self.assertEqual(list(directory.glob("*.zip")), [])

    async def test_backup_requires_paths(self) -> None:
        rid = await self._game()
        async with self.factory() as session:
            with self.assertRaises(HTTPException) as ctx:
                await backup_game_saves(rid, session)
            self.assertEqual(ctx.exception.status_code, 422)
