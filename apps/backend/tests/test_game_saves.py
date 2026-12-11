"""游戏扩展配置与存档备份接口。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.game_saves import (
    GameConfigIn,
    GameLaunch,
    _auto_backup,
    backup_game_saves,
    get_game_config,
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
                name = await _auto_backup(session, rid, config)
                self.assertIsNotNone(name)
                assert name is not None
                self.assertTrue((directory / name).exists())

    async def test_auto_backup_skips_without_paths(self) -> None:
        rid = await self._game({"game": {"autoBackup": True}})
        async with self.factory() as session:
            config = await get_game_config(rid, session)
            self.assertIsNone(await _auto_backup(session, rid, config))

    async def test_backup_requires_paths(self) -> None:
        rid = await self._game()
        async with self.factory() as session:
            with self.assertRaises(HTTPException) as ctx:
                await backup_game_saves(rid, session)
            self.assertEqual(ctx.exception.status_code, 422)
