"""导入忽略规则端到端：持久化 → 预览排除 → 确认导入 → 后台导入。

覆盖真实链路，而不是只测 `ImportRules.classify` 的单元行为：
- 规则经 `/import-suggestions/rules` 写入后，新请求（新会话）仍生效；
- 预览 API 对被排除文件给出 pattern / min_size 原因，且只把正常文件算进计划；
- 确认后走 `create_import` 的异步任务，被排除文件不复制入库、不产生集；
- 监视式（无 preview）后台导入同样遵守已保存的规则。
"""

from __future__ import annotations

import asyncio
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api import imports, suggestions
from app.library.application.import_rules import ImportRules, load_rules
from app.library.application.import_service import ImportService
from app.library.application.media_probe import ProbeFields
from app.library.application.packages.layouts import layout_for
from app.library.application.preview_schemas import ImportPreviewIn
from app.library.application.schemas import ImportCreate, SourceKind
from app.library.domain.models import ResourceType
from app.library.infrastructure.import_job_store import ImportJobState, ImportJobStore
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate
from app.library.application import watch_bridge
from app.shared.utils.file_watcher import EventType, FileEvent


class ImportRulesE2ETests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        db = self.tmp / "test.db"
        with sqlite3.connect(db) as conn:
            conn.row_factory = sqlite3.Row
            migrate(conn)
        conn.close()
        engine = create_async_engine(f"sqlite+aiosqlite:///{db.as_posix()}")
        self.addAsyncCleanup(engine.dispose)
        self.factory = async_sessionmaker(engine, expire_on_commit=False)
        self.root = self.tmp / "series"
        self.root.mkdir()
        self.library = self.tmp / "library"
        self.store = ImportJobStore()
        for patcher in (
            patch.object(imports, "get_session_factory", return_value=self.factory),
            patch.object(imports, "job_store", self.store),
            patch.object(imports, "ai_title_for", AsyncMock(return_value="测试番剧")),
            patch(
                "app.library.application.smart_import.preferences.is_ai_enabled",
                AsyncMock(return_value=False),
            ),
            # 确认/后台导入都实例化 ImportService：落盘位置与探测全部隔离到临时目录。
            patch(
                "app.library.application.import_service.default_library_store",
                lambda _db: self.library,
            ),
            patch(
                "app.library.application.import_service.probe_media",
                lambda *_args: ProbeFields(),
            ),
            patch(
                "app.library.application.import_service.ai_title_for",
                AsyncMock(return_value="测试番剧"),
            ),
            patch("app.library.application.import_service.apply_ingest_cover", AsyncMock()),
            patch("app.library.application.import_service.try_register_thumbnail", AsyncMock()),
            patch("app.library.application.import_service.suggest_after_ingest", AsyncMock()),
            patch(
                "app.library.application.watch_bridge.default_library_store",
                lambda _db: self.library,
            ),
            patch("app.library.application.series_assets.generate_episode_covers", AsyncMock()),
            patch("app.library.application.series_assets.register_subtitles", AsyncMock()),
            patch("app.scrape.application.enqueue.enqueue_search_after_import", AsyncMock()),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    # ---- helpers -----------------------------------------------------------

    def write_file(self, relative: str, payload: bytes) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return path

    def build_mixed_series(self) -> dict[str, Path]:
        """正常一集 + 过小一集 + sample 目录 + 样片目录。"""
        return {
            "good": self.write_file("S01E01.mkv", b"episode one bytes"),
            "tiny": self.write_file("S01E02.mkv", b"ab"),
            "sample": self.write_file("Sample/S01E01.sample.mkv", b"sample trailer bytes"),
            "pian": self.write_file("样片/S01E00.mkv", b"pian bytes"),
        }

    async def save_rules(self) -> ImportRules:
        rules = ImportRules(patterns=["sample", "样片"], min_bytes=16)
        async with self.factory() as session:
            saved = await suggestions.write_rules(rules, session)
        return saved

    def preview(self):
        return imports.preview_import(
            ImportPreviewIn(type=ResourceType.ANIME, path=str(self.root))
        )

    async def wait_imports(self) -> None:
        await asyncio.gather(*imports._import_tasks)
        # 让 submit_import 的 done callback 跑完（释放写锁）。
        await asyncio.sleep(0)

    async def assert_only_good_episode_imported(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            listed = await repo.list(ResourceType.ANIME, None, 10, 0, "desc")
            self.assertEqual(len(listed), 1)
            imported = await repo.get(listed[0].id)
            assert imported is not None
            self.assertEqual(
                [ep.episode_number for season in imported.seasons for ep in season.episodes],
                [1],
            )
            self.assertEqual(
                [Path(item.path).name for item in imported.files],
                ["S01E01.mkv"],
            )
        copied = sorted(
            path.relative_to(self.library).as_posix()
            for path in self.library.rglob("*.mkv")
        )
        self.assertEqual(copied, ["anime/1/seasons/01/S01E01.mkv"])

    # ---- tests -------------------------------------------------------------

    async def test_rules_persist_in_ai_preferences_across_sessions(self) -> None:
        self.build_mixed_series()
        saved = await self.save_rules()
        self.assertEqual(saved.patterns, ["sample", "样片"])
        self.assertEqual(saved.min_bytes, 16)

        # 原始行确实落在 ai_preferences(key='import_rules')，并且新会话读取一致。
        async with self.factory() as session:
            raw = (
                await session.execute(
                    text("SELECT value FROM ai_preferences WHERE key = 'import_rules'")
                )
            ).scalar_one()
            self.assertIn('"min_bytes":16', raw)
            self.assertIn("样片", raw)
            self.assertEqual(await load_rules(session), saved)
            self.assertEqual(await suggestions.read_rules(session), saved)

    async def test_preview_reports_reasons_and_confirmed_import_skips_ignored(self) -> None:
        files = self.build_mixed_series()
        await self.save_rules()

        preview = await self.preview()
        self.assertTrue(preview.ok, preview.message)
        self.assertIsNotNone(preview.plan_id)
        # 被排除文件仍作为 source_files 交给前端（编辑器要能改判），但不计入计划。
        self.assertEqual(
            set(preview.source_files),
            {"S01E01.mkv", "S01E02.mkv", "Sample/S01E01.sample.mkv", "样片/S01E00.mkv"},
        )
        self.assertEqual(preview.total_files, 1)
        self.assertEqual(
            [ep.file for season in preview.seasons for ep in season.episodes],
            ["S01E01.mkv"],
        )
        reasons = dict(
            line.split(" · ", 1) for line in preview.details if " · " in line
        )
        # details 用相对路径原样拼接（Windows 下是反斜杠）。
        sample = str(Path("Sample/S01E01.sample.mkv"))
        pian = str(Path("样片/S01E00.mkv"))
        self.assertEqual(reasons[sample], "匹配规则 sample")
        self.assertEqual(reasons[pian], "匹配规则 样片")
        self.assertEqual(reasons["S01E02.mkv"], "小于 16 字节")
        self.assertNotIn("S01E01.mkv", reasons)

        created = await imports.create_import(
            ImportCreate(
                type=ResourceType.ANIME,
                source_kind=SourceKind.DIRECTORY,
                paths=[str(self.root)],
                plan_id=preview.plan_id,
            )
        )
        await self.wait_imports()
        job = self.store.get(created.job_id)
        assert job is not None
        self.assertEqual(job.status, "done")
        self.assertEqual(job.imported, 1)
        self.assertEqual(job.skipped_error, 0)
        self.assertEqual(job.skipped_duplicate, 0)
        self.assertIn("S01E02.mkv · 小于 16 字节", job.details)

        await self.assert_only_good_episode_imported()
        # 入库是复制，不是移动：源文件全部保留。
        for path in files.values():
            self.assertTrue(path.exists(), path)

    async def test_background_series_import_honours_saved_rules(self) -> None:
        """监视目录首次识别走 `ImportService.run`（无预览），规则同样生效。"""
        self.build_mixed_series()
        await self.save_rules()

        async with self.factory() as session:
            repo = ResourceRepository(session)
            service = ImportService(repo, store_root=self.library, probe=lambda *_: ProbeFields())
            job = ImportJobState(id="watcher")
            await service.run(job, ResourceType.ANIME, "directory", [str(self.root)])

        self.assertEqual(job.imported, 1)
        self.assertEqual(job.skipped_error, 0)
        self.assertIn("S01E02.mkv · 小于 16 字节", job.details)
        await self.assert_only_good_episode_imported()

    async def test_watcher_incremental_append_honours_saved_rules(self) -> None:
        """既有系列的监视新增文件（_append_events）同样跳过忽略规则命中的文件。"""
        self.write_file("S01E01.mkv", b"episode one bytes")
        await self.save_rules()
        async with self.factory() as session:
            repo = ResourceRepository(session)
            bootstrap = ImportJobState(id="watcher-bootstrap")
            await ImportService(
                repo, store_root=self.library, probe=lambda *_: ProbeFields()
            ).run(bootstrap, ResourceType.ANIME, "directory", [str(self.root)])
            self.assertEqual(bootstrap.imported, 1)
            existing = await repo.find_by_import_source(str(self.root.resolve()))
            assert existing is not None

            good = self.write_file("S01E03.mkv", b"episode three bytes")
            tiny = self.write_file("S01E02.mkv", b"ab")
            sample = self.write_file("Sample/S01E04.sample.mkv", b"sample trailer bytes")
            events = [
                FileEvent(EventType.CREATE, str(path), str(path), False, ResourceType.ANIME)
                for path in (tiny, good, sample)
            ]
            await watch_bridge._append_events(
                repo,
                existing,
                ResourceType.ANIME,
                layout_for(ResourceType.ANIME),
                str(self.root.resolve()),
                events,
            )
            imported = await repo.get(existing.id)
            assert imported is not None
            self.assertEqual(
                [ep.episode_number for season in imported.seasons for ep in season.episodes],
                [1, 3],
            )
        copied = sorted(path.name for path in self.library.rglob("*.mkv"))
        self.assertEqual(copied, ["S01E01.mkv", "S01E03.mkv"])


class ImportRulesFileImportE2ETests(unittest.IsolatedAsyncioTestCase):
    """单文件/目录后台导入（monitor 的 file 事件路径）也遵守规则。"""

    async def asyncSetUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        db = self.tmp / "test.db"
        with sqlite3.connect(db) as conn:
            conn.row_factory = sqlite3.Row
            migrate(conn)
        conn.close()
        engine = create_async_engine(f"sqlite+aiosqlite:///{db.as_posix()}")
        self.addAsyncCleanup(engine.dispose)
        self.factory = async_sessionmaker(engine, expire_on_commit=False)
        self.library = self.tmp / "library"
        self.store = ImportJobStore()
        for patcher in (
            patch.object(imports, "get_session_factory", return_value=self.factory),
            patch.object(imports, "job_store", self.store),
            patch(
                "app.library.application.import_service.default_library_store",
                lambda _db: self.library,
            ),
            patch(
                "app.library.application.import_service.probe_media",
                lambda *_args: ProbeFields(),
            ),
            patch(
                "app.library.application.import_service.ai_title_for",
                AsyncMock(return_value="测试视频"),
            ),
            patch("app.library.application.import_service.apply_ingest_cover", AsyncMock()),
            patch("app.library.application.import_service.try_register_thumbnail", AsyncMock()),
            patch("app.library.application.import_service.suggest_after_ingest", AsyncMock()),
            patch("app.scrape.application.enqueue.enqueue_search_after_import", AsyncMock()),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    async def test_file_import_skips_matching_and_tiny_files(self) -> None:
        clips = self.tmp / "clips"
        clips.mkdir()
        good = clips / "movie.mp4"
        good.write_bytes(b"x" * 32)
        tiny = clips / "tiny.mp4"
        tiny.write_bytes(b"xy")
        trailer = clips / "movie.trailer.mp4"
        trailer.write_bytes(b"y" * 32)

        async with self.factory() as session:
            await suggestions.write_rules(
                ImportRules(patterns=["*trailer*"], min_bytes=16), session
            )

        created = await imports.create_import(
            ImportCreate(
                type=ResourceType.VIDEO,
                source_kind=SourceKind.FILE,
                paths=[str(good), str(tiny), str(trailer)],
            )
        )
        await asyncio.gather(*imports._import_tasks)
        await asyncio.sleep(0)
        job = self.store.get(created.job_id)
        assert job is not None
        self.assertEqual(job.status, "done")
        self.assertEqual(job.imported, 1)
        self.assertIn("tiny.mp4 · 小于 16 字节", job.details)
        self.assertIn("movie.trailer.mp4 · 匹配规则 *trailer*", job.details)

        async with self.factory() as session:
            listed = await ResourceRepository(session).list(ResourceType.VIDEO, None, 10, 0, "desc")
            self.assertEqual(len(listed), 1)
            # 单文件视频按布局改名为 primary.mp4；只断言唯一一份正片文件入库。
            self.assertEqual([Path(item.path).name for item in listed[0].files], ["primary.mp4"])

    async def test_relative_directory_path_is_classified_against_resolved_root(self) -> None:
        """目录导入允许相对路径：规则按解析后的真实根目录计算相对路径，不应崩溃。"""
        images = self.tmp / "images"
        images.mkdir()
        (images / "a.jpg").write_bytes(b"x" * 32)
        (images / "sample.jpg").write_bytes(b"x" * 32)
        async with self.factory() as session:
            await suggestions.write_rules(
                ImportRules(patterns=["sample*"], min_bytes=16), session
            )

        previous = os.getcwd()
        self.addCleanup(os.chdir, previous)
        os.chdir(self.tmp)
        try:
            async with self.factory() as session:
                repo = ResourceRepository(session)
                job = ImportJobState(id="relative")
                await ImportService(
                    repo, store_root=self.library, probe=lambda *_: ProbeFields()
                ).run(job, ResourceType.IMAGE, "directory", ["images"])
        finally:
            os.chdir(previous)

        self.assertEqual(job.imported, 1)
        self.assertIn("sample.jpg · 匹配规则 sample*", job.details)
