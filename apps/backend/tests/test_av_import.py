"""AV 目录导入的真实文件回归：单文件作品自动编号并回填番号元数据。"""

from __future__ import annotations

import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.application.import_service import ImportService
from app.library.domain.models import ResourceType
from app.library.infrastructure.import_job_store import ImportJobState
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate
from app.shared.fs.file_ops import FileOps

FIXTURE = Path(__file__).parent / "fixtures" / "black.mp4"


class AvDirectoryImportTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        db_path = self.root / "t.db"
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.folder = self.root / "SSIS-001 2021-02-18 一ヶ月間の禁欲生活"
        self.folder.mkdir()
        shutil.copyfile(FIXTURE, self.folder / "SSIS-001.mp4")

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def test_single_file_work_gets_code_metadata(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            job = ImportJobState(id="av-import")
            await ImportService(repo, store_root=self.root / "library", file_ops=FileOps()).run(
                job,
                ResourceType.AV,
                "directory",
                [str(self.folder)],
                auto_scrape=False,
            )
            self.assertEqual(job.imported, 1)
            rows = await repo.list(ResourceType.AV)
            self.assertEqual(len(rows), 1)
            resource = await repo.get(rows[0].id)
            self.assertIsNotNone(resource)
            assert resource is not None
            self.assertEqual(resource.type, ResourceType.AV)
            self.assertEqual(resource.title, "一ヶ月間の禁欲生活")
            self.assertEqual(resource.catalog.source_id, "SSIS-001")
            self.assertEqual(resource.catalog.date, "2021-02-18")
            self.assertEqual(resource.catalog.platform, "S1")
            self.assertEqual(resource.catalog.source, "local-av")
            episodes = [episode for season in resource.seasons for episode in season.episodes]
            self.assertEqual(len(episodes), 1)
            self.assertTrue((self.root / "library").is_dir())
