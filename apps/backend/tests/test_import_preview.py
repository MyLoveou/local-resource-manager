"""导入预览：目录扫描与计划摘要。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api import imports
from app.library.application.confirmed_import import consume_plan, load_plan
from app.library.application.import_preview import collect_videos, summarize
from app.library.application.import_service import ImportService
from app.library.application.media_probe import ProbeFields
from app.library.application.preview_schemas import FileAssignment, ImportPreviewIn, PlanRevision
from app.library.application.schemas import ImportCreate, SourceKind
from app.library.application.series_plan import PlannedItem
from app.library.domain.models import ResourceType
from app.library.infrastructure.import_job_store import ImportJobState, ImportJobStore
from app.library.infrastructure.repositories import CategoryRepository, ResourceRepository
from app.shared.db.migrations import migrate


class CollectTests(unittest.TestCase):
    def test_only_video_files(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        (root / "a.mkv").write_bytes(b"")
        (root / "b.mp4").write_bytes(b"")
        (root / "c.txt").write_bytes(b"")
        (root / ".hidden.mkv").write_bytes(b"")
        (root / "sub").mkdir()
        (root / "sub" / "d.mkv").write_bytes(b"")

        names = sorted(path.name for path in collect_videos(root))
        self.assertEqual(names, ["a.mkv", "b.mp4", "d.mkv"])


class SummarizeTests(unittest.TestCase):
    def _item(self, name: str, kind: str, season: int = 1, episode: int | None = 1, title=None):
        return PlannedItem(
            Path(name), kind, season, episode, f"seasons/{season:02d}/x{Path(name).suffix}", title
        )

    def test_groups_by_season(self) -> None:
        items = [
            self._item("s02e01.mkv", "episode", 2, 1),
            self._item("s01e02.mkv", "episode", 1, 2),
            self._item("s01e01.mkv", "episode", 1, 1, "开场"),
        ]
        summary = summarize(items)
        self.assertEqual(list(summary.seasons), [1, 2])
        self.assertEqual([ep.episode for ep in summary.seasons[1]], [1, 2])
        self.assertEqual(summary.seasons[1][0].title, "开场")

    def test_extras_are_separate(self) -> None:
        items = [
            self._item("a.mkv", "episode", 1, 1),
            self._item("ova.mkv", "extra", 0, None, "OVA 一"),
        ]
        summary = summarize(items)
        self.assertEqual(len(summary.extras), 1)
        self.assertEqual(summary.extras[0].title, "OVA 一")
        self.assertEqual(summary.total_files, 2)

    def test_empty_plan(self) -> None:
        summary = summarize([])
        self.assertEqual(summary.seasons, {})
        self.assertEqual(summary.extras, [])
        self.assertEqual(summary.total_files, 0)


class ConfirmedPlanTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db = Path(tmp.name).resolve() / 'test.db'
        with sqlite3.connect(db) as conn:
            conn.row_factory = sqlite3.Row
            migrate(conn)
        conn.close()
        engine = create_async_engine(f'sqlite+aiosqlite:///{db.as_posix()}')
        self.addAsyncCleanup(engine.dispose)
        self.factory = async_sessionmaker(engine, expire_on_commit=False)
        self.root = Path(tmp.name).resolve() / 'series'
        self.root.mkdir()
        self.episode = self.root / 'S01E01.mkv'
        self.episode.write_bytes(b'first episode')
        for patcher in (
            patch.object(imports, 'get_session_factory', return_value=self.factory),
            patch.object(imports, 'job_store', ImportJobStore()),
            patch.object(imports, 'ai_title_for', AsyncMock(return_value='已确认标题')),
            patch('app.library.application.smart_import.preferences.is_ai_enabled', AsyncMock(return_value=False)),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    async def preview(self):
        return await imports.preview_import(ImportPreviewIn(type=ResourceType.ANIME, path=str(self.root)))

    def request(self, plan_id: str):
        return ImportCreate(type=ResourceType.ANIME, source_kind=SourceKind.DIRECTORY,
                            paths=[str(self.root)], plan_id=plan_id)

    async def test_plan_is_bound_to_selected_preview_and_single_use(self) -> None:
        first = await self.preview()
        imports.ai_title_for.return_value = '另一个预览标题'
        second = await self.preview()
        self.assertNotEqual(first.plan_id, second.plan_id)
        async with self.factory() as session:
            saved = await load_plan(session, first.plan_id)
            self.assertEqual(saved.title, first.title)
            self.assertEqual(saved.explained.items[0].episode, 1)
            self.assertTrue(await consume_plan(session, first.plan_id))
            self.assertIsNone(await load_plan(session, first.plan_id))
            self.assertIsNotNone(await load_plan(session, second.plan_id))

    async def test_changed_source_lists_paths_without_creating_job(self) -> None:
        preview = await self.preview()
        self.episode.write_bytes(b'changed content with a different size')
        (self.root / 'S01E02.mkv').write_bytes(b'new')
        with self.assertRaises(HTTPException) as err:
            await imports.create_import(self.request(preview.plan_id))
        self.assertEqual(err.exception.status_code, 409)
        self.assertEqual(err.exception.detail['files'], ['S01E01.mkv', 'S01E02.mkv'])
        self.assertFalse(imports.job_store.is_running())

    async def test_confirmed_plan_applies_title_episode_and_selected_metadata(self) -> None:
        (self.root / "S01E02.mkv").write_bytes(self.episode.read_bytes())
        (self.root / "S01E03.mkv").write_bytes(b"bonus content")
        (self.root / "S01E01.srt").write_text("1\n00:00:00,100 --> 00:00:01,000\nhello", encoding="utf8")
        preview = await self.preview()
        self.assertFalse(preview.ok)
        with self.assertRaises(HTTPException) as err:
            await imports.create_import(self.request(preview.draft_id))
        self.assertEqual(err.exception.status_code, 409)
        draft = preview.draft_id
        preview = await imports.revise_import(draft, PlanRevision(files=[
            FileAssignment(file="S01E01.mkv", kind="episode", season=2, episode=7),
            FileAssignment(file="S01E02.mkv", kind="exclude"),
            FileAssignment(file="S01E03.mkv", kind="extra"),
        ]))
        self.assertTrue(preview.ok)
        async with self.factory() as session:
            self.assertIsNone(await load_plan(session, draft))
            plan = await load_plan(session, preview.plan_id)
            repo = ResourceRepository(session)
            category = await CategoryRepository(session).create(ResourceType.ANIME, None, '待观看')
            service = ImportService(repo, store_root=self.root.parent / 'library', probe=lambda *_: ProbeFields())
            job = ImportJobState(id='confirmed')
            with (
                patch.object(service, 'plan_series', side_effect=AssertionError('plan rerun')),
                patch('app.library.application.import_service.ai_title_for', side_effect=AssertionError('title rerun')),
                patch('app.library.application.import_service.apply_ingest_cover', AsyncMock()),
                patch('app.library.application.import_service.try_register_thumbnail', AsyncMock()),
                patch('app.library.application.series_assets.generate_episode_covers', AsyncMock()),
                patch('app.scrape.application.enqueue.enqueue_search_after_import', AsyncMock()),
            ):
                await service.run(
                    job, ResourceType.ANIME, 'directory', [str(self.root)], confirmed=plan,
                    category_ids=[category.id], tag_names=['新番'],
                )
            self.assertEqual(job.imported, 1)
            listed = (await repo.list(ResourceType.ANIME, None, 10, 0, 'desc'))[0]
            imported = await repo.get(listed.id)
            self.assertEqual(imported.title, preview.title)
            self.assertEqual([season.season_number for season in imported.seasons], [2])
            self.assertEqual([ep.episode_number for ep in imported.seasons[0].episodes], [7])
            self.assertEqual(len(imported.extras), 1)
            package = self.root.parent / 'library'
            self.assertEqual(sorted(p.name for p in package.rglob('*.mkv')), ['S01E03.mkv', 'S02E07.mkv'])
            self.assertTrue(any(package.rglob('S01E01.srt')))
            self.assertEqual([item.name for item in imported.categories], ['待观看'])
            self.assertEqual([item.name for item in imported.tags], ['新番'])
            self.assertTrue(self.episode.exists())

    async def test_duplicate_content_is_reported_before_confirmation(self) -> None:
        (self.root / 'S01E02.mkv').write_bytes(self.episode.read_bytes())
        preview = await self.preview()
        self.assertFalse(preview.ok)
        self.assertIsNone(preview.plan_id)
        self.assertEqual(preview.duplicates, ['S01E01.mkv', 'S01E02.mkv'])

    async def test_conflict_revision_requires_each_original_file_and_unique_episode(self) -> None:
        other = self.root / "second S01E01.mkv"
        other.write_bytes(b"another episode")
        draft = await self.preview()
        self.assertFalse(draft.ok)
        self.assertEqual(set(draft.source_files), {self.episode.name, other.name})
        first = FileAssignment(file=self.episode.name, kind="episode", season=1, episode=1)
        for files in ([first], [first, first], [first, first.model_copy(update={'file': '../outside.mkv'})],
                      [first, first.model_copy(update={'file': other.name})]):
            with self.subTest(files=files), self.assertRaises(HTTPException):
                await imports.revise_import(draft.draft_id, PlanRevision(files=files))
        revised = await imports.revise_import(draft.draft_id, PlanRevision(files=[
            first, FileAssignment(file=other.name, kind='episode', season=1, episode=2),
        ]))
        self.assertTrue(revised.plan_id)
        other.write_bytes(b"changed")
        with self.assertRaises(HTTPException) as err:
            await imports.create_import(self.request(revised.plan_id))
        self.assertEqual(err.exception.detail['files'], [other.name])
