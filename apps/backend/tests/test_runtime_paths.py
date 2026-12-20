"""Library-root path mapping: relative writes, legacy absolute reads, HTTP content."""

from __future__ import annotations

import asyncio
import os
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.resources import _library_file_or_404
from app.library.api import episode_paths as episode_paths_api
from app.library.application.import_service import ImportService
from app.library.domain.models import ResourceType
from app.library.infrastructure.import_job_store import ImportJobState
from app.library.infrastructure.repositories import ResourceRepository
from app.library.infrastructure.repositories_subtitles import SubtitleRepository
from app.main import app
from app.shared.config import settings
from app.shared.db import db as db_module
from app.shared.db.migrations import migrate
from app.shared.fs.file_ops import FileOps, set_import_storage_mode
from app.shared.runtime_paths import (
    LibraryPathError,
    LibraryPaths,
    resolve_library_path,
    set_library_root,
    stored_library_path_variants,
    to_stored_library_path,
)

_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000a4944415478da63000100000500010d0a2db40000000049454e44ae426082"
)


class LibraryPathsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve() / "library"
        self.paths = LibraryPaths(self.root)
        self.file = self.root / "image" / "1" / "Primary.PNG"
        self.file.parent.mkdir(parents=True)
        self.file.write_bytes(_PNG)

    def tearDown(self) -> None:
        set_library_root(None)
        self._tmp.cleanup()

    def test_managed_path_roundtrip_is_posix_relative(self) -> None:
        stored = self.paths.to_stored(self.file)
        self.assertEqual(stored, "image/1/Primary.PNG")
        self.assertNotIn("\\", stored)
        self.assertEqual(self.paths.resolve(stored), self.file.resolve())

    @unittest.skipUnless(os.name == "nt", "Windows case-insensitive drive paths")
    def test_drive_and_case_differences_are_matched(self) -> None:
        variant = Path(str(self.file).upper())
        self.assertEqual(self.paths.to_relative(variant).casefold(), "image/1/primary.png")
        self.assertEqual(self.paths.resolve("image/1/PRIMARY.png"), self.file.resolve())

    def test_external_and_legacy_absolute_paths_pass_through(self) -> None:
        outside = str(Path(self._tmp.name).resolve() / "elsewhere" / "film.mkv")
        self.assertEqual(self.paths.to_stored(outside), outside)
        self.assertEqual(self.paths.resolve(outside), Path(outside))
        self.assertEqual(self.paths.resolve_text(outside), outside)
        legacy = str(self.root / "old" / "cover.jpg")
        self.assertEqual(self.paths.to_stored(legacy), "old/cover.jpg")
        self.assertEqual(self.paths.resolve(legacy), Path(legacy))
        self.assertIn(legacy, self.paths.variants(self.root / "old" / "cover.jpg"))

    def test_relative_traversal_and_drive_relative_are_rejected(self) -> None:
        for unsafe in ("../outside.bin", "image/../../outside.bin", ".", "C:escape.bin"):
            with self.subTest(unsafe=unsafe), self.assertRaises(LibraryPathError):
                self.paths.resolve(unsafe)
        with self.assertRaises(LibraryPathError):
            self.paths.to_relative(Path(self._tmp.name).resolve() / "outside.bin")

    def test_switch_root_resolves_same_relative_row_elsewhere(self) -> None:
        stored = "image/1/Primary.PNG"
        other = Path(self._tmp.name).resolve() / "other-library"
        (other / "image" / "1").mkdir(parents=True)
        (other / stored).write_bytes(_PNG)
        set_library_root(self.root)
        self.assertEqual(resolve_library_path(stored), self.file.resolve())
        set_library_root(other)
        self.assertEqual(resolve_library_path(stored), (other / stored).resolve())
        self.assertEqual(to_stored_library_path(other / stored), stored)
        self.assertEqual(stored_library_path_variants(other / stored)[0], str(other / stored))


class RelativeImportReadTests(unittest.IsolatedAsyncioTestCase):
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
        set_library_root(self.store)
        set_import_storage_mode("auto")

    async def asyncTearDown(self) -> None:
        set_import_storage_mode("auto")
        set_library_root(None)
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _import_image(self) -> tuple[int, Path]:
        source = self.root / "source.png"
        source.write_bytes(_PNG)
        async with self.factory() as session:
            job = ImportJobState(id="relative-import")
            await ImportService(
                ResourceRepository(session),
                store_root=self.store,
                file_ops=FileOps(),
                storage_mode="copy",
            ).run(job, ResourceType.IMAGE, "file", [str(source)])
            self.assertEqual(job.imported, 1)
            self.assertEqual(job.skipped_error, 0)
            resource_id = int(
                await session.scalar(text("SELECT id FROM resources ORDER BY id DESC LIMIT 1"))
            )
        return resource_id, source

    async def test_new_import_stores_relative_and_reads_absolute(self) -> None:
        resource_id, source = await self._import_image()
        conn = sqlite3.connect(self.db_path)
        try:
            path, role = conn.execute("SELECT path, role FROM files WHERE role='primary'").fetchone()
        finally:
            conn.close()
        self.assertEqual(role, "primary")
        self.assertEqual(path, "image/1/primary.png")
        self.assertFalse(Path(path).is_absolute())
        async with self.factory() as session:
            repo = ResourceRepository(session)
            file_row = await repo.get_file_by_role(resource_id, "primary")
            assert file_row is not None
            self.assertEqual(Path(file_row.path), self.store / "image" / "1" / "primary.png")
            resource = await repo.get(resource_id)
            assert resource is not None
            self.assertTrue(all(Path(item.path).is_absolute() for item in resource.files))
            self.assertTrue(all(Path(item.path).is_file() for item in resource.files))

        moved = self.root / "moved-library"
        shutil.copytree(self.store, moved)
        set_library_root(moved)
        async with self.factory() as session:
            moved_row = await ResourceRepository(session).get_file_by_role(resource_id, "primary")
            assert moved_row is not None
            self.assertEqual(Path(moved_row.path), moved / "image" / "1" / "primary.png")
            self.assertTrue(Path(moved_row.path).is_file())
        self.assertTrue(source.is_file())

    async def test_raw_sql_subtitle_reader_resolves_relative_rows(self) -> None:
        resource_id, _ = await self._import_image()
        subtitle = self.store / "image" / str(resource_id) / "subs" / "sample.srt"
        subtitle.parent.mkdir(parents=True)
        subtitle.write_text("1\n00:00:00,000 --> 00:00:01,000\nhi\n", encoding="utf-8")
        async with self.factory() as session:
            repo = ResourceRepository(session)
            file_row = await repo.add_file(
                resource_id,
                path=str(subtitle),
                sha256=None,
                size=subtitle.stat().st_size,
                format_="srt",
                role="subtitle",
                commit=False,
            )
            await SubtitleRepository(session).attach(resource_id, file_row.id)
            await session.commit()
        async with self.factory() as session:
            items = await SubtitleRepository(session).list_for_resource(resource_id)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["path"], str(subtitle.resolve()))
        self.assertTrue(Path(items[0]["path"]).is_file())

    async def test_episode_edit_helpers_use_relative_and_legacy_spellings(self) -> None:
        resource_id, _ = await self._import_image()
        dest = self.store / "image" / "1" / "primary.png"
        async with self.factory() as session:
            self.assertEqual(await episode_paths_api.count_references(session, dest), 1)
        self.assertEqual(episode_paths_api.stored(dest), "image/1/primary.png")
        self.assertEqual(episode_paths_api.resolve("image/1/primary.png"), dest.resolve())


class ContentEndpointCompatibilityTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.db_path = self.root / "t.db"
        self.store = self.root / "library"
        self.store.mkdir()
        self._previous_db = settings.db_path
        self._previous_token = settings.token
        settings.db_path = self.db_path
        settings.token = ""
        set_library_root(self.store)
        set_import_storage_mode("auto")
        db_module._engine = None
        db_module._async_session_factory = None
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            migrate(conn)
            legacy = self.store / "legacy" / "primary.bin"
            legacy.parent.mkdir(parents=True)
            legacy.write_bytes(b"legacy-absolute")
            thumb = self.store / "image" / "2" / "thumbs" / "grid.webp"
            thumb.parent.mkdir(parents=True)
            thumb.write_bytes(b"relative-thumb")
            conn.execute("INSERT INTO resources(id,type,title,status) VALUES(1,'image','old','active')")
            conn.execute("INSERT INTO resources(id,type,title,status) VALUES(2,'image','new','active')")
            conn.execute("INSERT INTO files(resource_id,path,role) VALUES(1,?,'primary')", (str(legacy),))
            conn.execute("INSERT INTO files(resource_id,path,role) VALUES(2,'image/2/primary.bin','primary')")
            conn.execute("INSERT INTO files(resource_id,path,role) VALUES(2,'image/2/thumbs/grid.webp','thumbnail')")
            conn.commit()
        finally:
            conn.close()
        primary = self.store / "image" / "2" / "primary.bin"
        primary.write_bytes(b"relative-primary")
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()
        asyncio.run(db_module.dispose_engine())
        settings.db_path = self._previous_db
        settings.token = self._previous_token
        db_module._engine = None
        db_module._async_session_factory = None
        set_import_storage_mode("auto")
        set_library_root(None)
        self._tmp.cleanup()

    def test_absolute_and_relative_primary_and_thumbnail_content(self) -> None:
        legacy = self.client.get("/library/resources/1/content")
        relative = self.client.get("/library/resources/2/content")
        thumb = self.client.get("/library/resources/2/files/3/content")
        self.assertEqual((legacy.status_code, legacy.content), (200, b"legacy-absolute"))
        self.assertEqual((relative.status_code, relative.content), (200, b"relative-primary"))
        self.assertEqual((thumb.status_code, thumb.content), (200, b"relative-thumb"))
        self.assertIn("max-age=86400", thumb.headers.get("cache-control", ""))

    def test_direct_reader_rejects_escape_relative_path(self) -> None:
        with self.assertRaises(HTTPException) as raised:
            _library_file_or_404("../outside.bin")
        self.assertEqual(raised.exception.status_code, 404)
