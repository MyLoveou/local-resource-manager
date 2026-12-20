"""Hardlink/copy placement, package role boundaries, and persisted mode settings."""

from __future__ import annotations

import errno
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.application.import_service import ImportService
from app.library.application.packages.resource_package import ResourcePackage
from app.library.domain.models import ResourceType
from app.library.infrastructure.import_job_store import ImportJobState
from app.library.infrastructure.repositories import ResourceRepository
from app.settings.application.schemas import SystemSettingPatch
from app.settings.application.service import pathc_system_settings
from app.shared.db.migrations import migrate
from app.shared.fs.file_ops import (
    FileOps,
    get_import_storage_mode,
    same_volume,
    set_import_storage_mode,
    volume_serial,
)
from app.shared.runtime_paths import set_library_root

_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000a4944415478da63000100000500010d0a2db40000000049454e44ae426082"
)


class FilePlacementTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.source = self.root / "source.bin"
        self.source.write_bytes(b"original-media-" * 100)
        self.store = self.root / "library"
        self.ops = FileOps()
        set_import_storage_mode("auto")

    def tearDown(self) -> None:
        set_import_storage_mode("auto")
        set_library_root(None)
        self._tmp.cleanup()

    def test_auto_same_volume_links_and_keeps_source(self) -> None:
        dest = self.store / "image" / "1" / "auto.bin"
        placed = self.ops.place(self.source, dest, mode="auto")
        self.assertEqual(placed, dest)
        self.assertTrue(self.source.is_file())
        self.assertTrue(os.path.samefile(self.source, dest))
        self.assertEqual(dest.read_bytes(), self.source.read_bytes())
        self.assertTrue(same_volume(self.source, dest))
        self.assertTrue(volume_serial(dest) is None or isinstance(volume_serial(dest), str))

    def test_copy_mode_and_cross_volume_do_not_link(self) -> None:
        copied = self.store / "copy" / "file.bin"
        self.ops.place(self.source, copied, mode="copy")
        self.assertFalse(os.path.samefile(self.source, copied))

        dest = self.store / "other-volume" / "file.bin"
        with patch("app.shared.fs.file_ops.same_volume", return_value=False) as same:
            with patch("app.shared.fs.file_ops.os.link") as linker:
                self.ops.place(self.source, dest, mode="auto")
        same.assert_called_once()
        linker.assert_not_called()
        self.assertFalse(os.path.samefile(self.source, dest))
        self.assertEqual(dest.read_bytes(), self.source.read_bytes())
        self.assertTrue(self.source.is_file())

    def test_hardlink_failure_falls_back_to_copy(self) -> None:
        for mode in ("auto", "hardlink"):
            with self.subTest(mode=mode):
                dest = self.store / mode / "file.bin"
                with patch("app.shared.fs.file_ops.same_volume", return_value=True):
                    with patch(
                        "app.shared.fs.file_ops.os.link",
                        side_effect=OSError(errno.EPERM, "hardlinks unsupported"),
                    ):
                        self.ops.place(self.source, dest, mode=mode)
                self.assertTrue(dest.is_file())
                self.assertFalse(os.path.samefile(self.source, dest))
                self.assertEqual(dest.read_bytes(), self.source.read_bytes())
                self.assertTrue(self.source.is_file())

    def test_package_only_applies_strategy_to_owned_content(self) -> None:
        package = ResourcePackage(
            self.store,
            ResourceType.IMAGE,
            1,
            self.ops,
            cover_falls_back_to_primary=True,
            storage_mode="auto",
        )
        primary = package.put_primary(self.source)
        cover = package.put_cover(self.source)
        page = package.put_relative(self.source, "pages/001.bin")
        self.assertTrue(os.path.samefile(self.source, primary))
        self.assertTrue(os.path.samefile(self.source, page))
        self.assertFalse(os.path.samefile(self.source, cover))
        self.assertEqual(cover.read_bytes(), self.source.read_bytes())

    def test_invalid_runtime_mode_falls_back_to_auto(self) -> None:
        self.assertEqual(set_import_storage_mode("move"), "auto")
        self.assertEqual(get_import_storage_mode(), "auto")


class ImportStorageIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.db_path = self.root / "t.db"
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.store = self.root / "library"
        self.source = self.root / "source.png"
        self.source.write_bytes(_PNG)
        set_library_root(self.store)
        set_import_storage_mode("auto")

    async def asyncTearDown(self) -> None:
        set_import_storage_mode("auto")
        set_library_root(None)
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _import(self, mode: str) -> ImportJobState:
        async with self.factory() as session:
            job = ImportJobState(id=f"mode-{mode}")
            await ImportService(
                ResourceRepository(session),
                store_root=self.store,
                file_ops=FileOps(),
                storage_mode=mode,
            ).run(job, ResourceType.IMAGE, "file", [str(self.source)])
            return job

    def _primary_raw_and_path(self) -> tuple[str, Path]:
        conn = sqlite3.connect(self.db_path)
        try:
            raw = conn.execute("SELECT path FROM files WHERE role='primary'").fetchone()[0]
        finally:
            conn.close()
        return raw, self.store / "image" / "1" / "primary.png"

    async def test_auto_import_hardlinks_owned_primary(self) -> None:
        job = await self._import("auto")
        self.assertEqual((job.imported, job.skipped_error), (1, 0))
        raw, dest = self._primary_raw_and_path()
        self.assertEqual(raw, "image/1/primary.png")
        self.assertTrue(self.source.is_file())
        self.assertTrue(os.path.samefile(self.source, dest))
        self.assertEqual(dest.read_bytes(), self.source.read_bytes())
        async with self.factory() as session:
            row = await ResourceRepository(session).get_file_by_role(1, "primary")
            assert row is not None
            self.assertEqual(row.path, str(dest))

    async def test_unsupported_hardlink_still_imports_as_copy(self) -> None:
        with patch("app.shared.fs.file_ops.same_volume", return_value=True):
            with patch(
                "app.shared.fs.file_ops.os.link",
                side_effect=OSError(errno.EPERM, "hardlinks unsupported"),
            ):
                job = await self._import("hardlink")
        self.assertEqual((job.imported, job.skipped_error), (1, 0))
        raw, dest = self._primary_raw_and_path()
        self.assertEqual(raw, "image/1/primary.png")
        self.assertFalse(os.path.samefile(self.source, dest))
        self.assertEqual(dest.read_bytes(), self.source.read_bytes())
        self.assertTrue(self.source.is_file())

    async def test_cross_volume_auto_import_copies(self) -> None:
        with patch("app.shared.fs.file_ops.same_volume", return_value=False):
            with patch("app.shared.fs.file_ops.os.link") as linker:
                job = await self._import("auto")
        linker.assert_not_called()
        self.assertEqual((job.imported, job.skipped_error), (1, 0))
        _, dest = self._primary_raw_and_path()
        self.assertFalse(os.path.samefile(self.source, dest))
        self.assertTrue(self.source.is_file())


class ImportStorageSettingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.db_path = self.root / "t.db"
        conn = sqlite3.connect(self.db_path)
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        set_library_root(None)
        set_import_storage_mode("auto")

    async def asyncTearDown(self) -> None:
        set_import_storage_mode("auto")
        set_library_root(None)
        await self.engine.dispose()
        self._tmp.cleanup()

    async def test_mode_roundtrip_and_partial_patch_preserves_it(self) -> None:
        library = self.root / "media"
        library.mkdir()
        backup = self.root / "backups"
        async with self.factory() as session:
            view = await pathc_system_settings(
                session,
                SystemSettingPatch(library_path=str(library), import_storage_mode="hardlink"),
                self.db_path,
                "0.0.0",
            )
            self.assertEqual(view.system.import_storage_mode, "hardlink")
            self.assertTrue(view.system.library_available)
            self.assertEqual(get_import_storage_mode(), "hardlink")
            self.assertEqual(
                view.model_dump(by_alias=True)["system"]["importStorageMode"], "hardlink"
            )
            again = await pathc_system_settings(
                session,
                SystemSettingPatch(backup_dir=str(backup)),
                self.db_path,
                "0.0.0",
            )
            self.assertEqual(again.system.import_storage_mode, "hardlink")
            self.assertEqual(Path(again.system.library_path), library.resolve())
        conn = sqlite3.connect(self.db_path)
        try:
            raw = conn.execute(
                "SELECT value FROM settings WHERE key='system.settings'"
            ).fetchone()[0]
        finally:
            conn.close()
        stored = json.loads(raw)
        self.assertEqual(stored["import_storage_mode"], "hardlink")
        self.assertEqual(stored["library_path"], str(library))

    async def test_missing_library_is_reported_without_replacing_root(self) -> None:
        missing = self.root / "unplugged-drive" / "library"
        async with self.factory() as session:
            view = await pathc_system_settings(
                session,
                SystemSettingPatch(library_path=str(missing), import_storage_mode="copy"),
                self.db_path,
                "0.0.0",
            )
            self.assertFalse(view.system.library_available)
            self.assertEqual(Path(view.system.library_path), missing.resolve())
            self.assertEqual(get_import_storage_mode(), "copy")
        self.assertFalse(missing.exists())
