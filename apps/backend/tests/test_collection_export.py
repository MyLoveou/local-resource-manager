"""合集导出：全量文件、进度/取消、幂等重导出（F14）。"""

from __future__ import annotations

import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.shared.config as config
from app.library.application import export_progress
from app.library.application.collection_export import (
    ExportItem,
    ExportPlan,
    ExportReport,
    ExportSource,
    _Cancelled,
    _copy_atomic,
    clean_export_files,
    export_collection,
    plan_export,
    run_export,
)
from app.library.application.export_progress import (
    STATE_CANCELLED,
    STATE_DONE,
    STATE_RUNNING,
    ExportInProgress,
    ExportRun,
)
from app.library.domain.media_types import FILE_ROLE_EPISODE, FILE_ROLE_EXTRA, FILE_ROLE_PRIMARY
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate
from app.shared.errors import AppError


def _member(resource_id: int | None, title: str = "作品") -> Resource:
    return Resource(
        id=resource_id, type=ResourceType.ANIME, title=title, status=ResourceStatus.ACTIVE
    )


def _source(rid: int, role: str, path: str, **kwargs) -> ExportSource:
    return ExportSource(resource_id=rid, role=role, path=path, size=None, **kwargs)


class PlanExportTests(unittest.TestCase):
    """纯函数：成员顺序 + 每资源文件 → 待拷清单。"""

    def test_expands_primary_episode_and_extra(self) -> None:
        members = [_member(1, "我的作品")]
        sources = [
            _source(1, FILE_ROLE_PRIMARY, "D:/lib/a.mkv"),
            _source(1, FILE_ROLE_EPISODE, "D:/lib/a.S01E02.mkv", season_number=1, episode_number=2),
            _source(1, FILE_ROLE_EXTRA, "D:/lib/a.extra.jpg", ordinal=0),
            _source(1, FILE_ROLE_EXTRA, "D:/lib/b.extra.jpg", ordinal=1),
        ]
        plan = plan_export(members, sources)
        self.assertEqual(
            [item.name for item in plan.items],
            [
                "001_我的作品.mkv",
                "001_我的作品_S01E002.mkv",
                "001_我的作品_extra01.jpg",
                "001_我的作品_extra02.jpg",
            ],
        )
        self.assertEqual(plan.skipped, 0)

    def test_keeps_member_order_and_counts_skips(self) -> None:
        members = [_member(2, "B"), _member(None, "无 id"), _member(3, "无文件"), _member(1, "A")]
        sources = [_source(1, FILE_ROLE_PRIMARY, "a.jpg"), _source(2, FILE_ROLE_PRIMARY, "b.jpg")]
        plan = plan_export(members, sources)
        self.assertEqual([item.name for item in plan.items], ["001_B.jpg", "004_A.jpg"])
        self.assertEqual(plan.skipped, 2)

    def test_unsafe_title_is_sanitized(self) -> None:
        plan = plan_export([_member(1, 'a/b:c*"d?')], [_source(1, FILE_ROLE_PRIMARY, "x.mp4")])
        self.assertEqual(plan.items[0].name, "001_a_b_c__d_.mp4")


class RunExportTests(unittest.IsolatedAsyncioTestCase):
    """文件系统层：复制、幂等、覆盖、取消清理。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.target = self.root / "out"
        self.target.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _file(self, name: str, payload: bytes) -> Path:
        path = self.root / name
        path.write_bytes(payload)
        return path

    def _plan(self, *items: tuple[Path, str]) -> ExportPlan:
        return ExportPlan(
            items=[
                ExportItem(source=src, name=name, resource_id=1, role=FILE_ROLE_PRIMARY)
                for src, name in items
            ]
        )

    def _names(self) -> list[str]:
        return sorted(p.name for p in self.target.iterdir())

    async def test_copies_all_files_with_progress(self) -> None:
        a = self._file("a.mkv", b"aaaa")
        b = self._file("b.nfo", b"bb")
        plan = self._plan((a, "001_a.mkv"), (b, "001_a.nfo"))
        run = ExportRun(collection_id=1, target_dir=str(self.target))
        report = await run_export(plan, self.target, run)

        self.assertEqual(report.exported, 2)
        self.assertEqual(report.failed, 0)
        self.assertFalse(report.cancelled)
        self.assertEqual((run.total, run.done), (2, 2))
        self.assertEqual((self.target / "001_a.mkv").read_bytes(), b"aaaa")
        self.assertEqual((self.target / "001_a.nfo").read_bytes(), b"bb")
        self.assertEqual(self._names(), ["001_a.mkv", "001_a.nfo"])

    async def test_second_run_is_idempotent(self) -> None:
        a = self._file("a.mkv", b"aaaa")
        plan = self._plan((a, "001_a.mkv"))
        first = await run_export(plan, self.target, ExportRun(collection_id=1, target_dir=""))
        second = await run_export(plan, self.target, ExportRun(collection_id=1, target_dir=""))

        self.assertEqual(first.exported, 1)
        self.assertEqual(second.exported, 0)
        self.assertEqual(second.existing, 1)
        self.assertEqual(self._names(), ["001_a.mkv"])

    async def test_changed_source_overwrites_atomically(self) -> None:
        a = self._file("a.mkv", b"old")
        plan = self._plan((a, "001_a.mkv"))
        await run_export(plan, self.target, ExportRun(collection_id=1, target_dir=""))
        a.write_bytes(b"newer")
        report = await run_export(plan, self.target, ExportRun(collection_id=1, target_dir=""))
        self.assertEqual(report.overwritten, 1)
        self.assertEqual((self.target / "001_a.mkv").read_bytes(), b"newer")
        self.assertEqual(self._names(), ["001_a.mkv"])

    async def test_missing_source_is_skipped(self) -> None:
        plan = self._plan((self.root / "gone.mkv", "001_gone.mkv"))
        report = await run_export(plan, self.target, ExportRun(collection_id=1, target_dir=""))
        self.assertEqual(report.skipped, 1)
        self.assertEqual(report.exported, 0)
        self.assertEqual(self._names(), [])

    async def test_cancel_before_start_copies_nothing(self) -> None:
        a = self._file("a.mkv", b"aaaa")
        plan = self._plan((a, "001_a.mkv"))
        run = ExportRun(collection_id=1, target_dir="", state=STATE_CANCELLED)
        report = await run_export(plan, self.target, run)
        self.assertTrue(report.cancelled)
        self.assertEqual(report.exported, 0)
        self.assertEqual(self._names(), [])

    async def test_cancel_cleans_only_files_created_by_this_run(self) -> None:
        keep = self.target / "001_old.mkv"
        keep.write_bytes(b"previous export")
        made = self.target / "001_new.mkv"
        made.write_bytes(b"half")
        run = ExportRun(collection_id=1, target_dir="", state=STATE_CANCELLED)
        run.created.append(str(made))
        plan = ExportPlan()
        report = await run_export(plan, self.target, run)

        self.assertTrue(report.cancelled)
        self.assertEqual(report.cleaned, 1)
        self.assertEqual(self._names(), ["001_old.mkv"])
        self.assertEqual(run.created, [])

    async def test_copy_atomic_leaves_no_part_file_on_cancel(self) -> None:
        a = self._file("a.mkv", b"x" * 64)
        run = ExportRun(collection_id=1, target_dir="", state=STATE_CANCELLED)
        with self.assertRaises(_Cancelled):
            await asyncio.to_thread(_copy_atomic, a, self.target / "001_a.mkv", run)
        self.assertEqual(self._names(), [])

    async def test_report_defaults(self) -> None:
        self.assertEqual(ExportReport().exported, 0)

    async def test_clean_export_files_ignores_missing(self) -> None:
        made = self.target / "001_a.mkv"
        made.write_bytes(b"x")
        removed = clean_export_files([str(made), str(self.target / "missing.mkv")])
        self.assertEqual(removed, 1)
        self.assertEqual(self._names(), [])


class ExportSourcesTests(unittest.IsolatedAsyncioTestCase):
    """仓储只读视图：primary/剧集/特典一次取全，顺序稳定。"""

    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.db_path = self.root / "t.db"
        conn = sqlite3.connect(self.db_path)
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self._settings_patch = patch.object(config.settings, "db_path", self.db_path)
        self._settings_patch.start()

    async def asyncTearDown(self) -> None:
        self._settings_patch.stop()
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _seed(self) -> int:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=ResourceType.ANIME, title="作品", status=ResourceStatus.ACTIVE)
            )
            rid = resource.id
            assert rid is not None
            rows = [
                (rid, "primary", "D:/lib/main.mkv"),
                (rid, "episode", "D:/lib/e2.mkv"),
                (rid, "episode", "D:/lib/e1.mkv"),
                (rid, "extra", "D:/lib/x1.jpg"),
                (rid, "extra", "D:/lib/x2.jpg"),
                (rid, "thumbnail", "D:/lib/t.jpg"),
            ]
            ids: dict[str, int] = {}
            for _, role, path in rows:
                cur = await session.execute(
                    text("INSERT INTO files (resource_id, path, role) VALUES (:r, :p, :role)"),
                    {"r": rid, "p": path, "role": role},
                )
                ids[path] = int(cur.lastrowid or 0)
            season = await session.execute(
                text(
                    "INSERT INTO seasons (resource_id, season_number, sort_index) "
                    "VALUES (:r, 1, 0)"
                ),
                {"r": rid},
            )
            sid = int(season.lastrowid or 0)
            for number, path in ((2, "D:/lib/e2.mkv"), (1, "D:/lib/e1.mkv")):
                await session.execute(
                    text(
                        "INSERT INTO episodes (season_id, file_id, episode_number, sort_index, status)"
                        " VALUES (:s, :f, :n, 0, 'active')"
                    ),
                    {"s": sid, "f": ids[path], "n": number},
                )
            for order, path in enumerate(("D:/lib/x2.jpg", "D:/lib/x1.jpg")):
                await session.execute(
                    text(
                        "INSERT INTO extras (resource_id, file_id, title, sort_index, status)"
                        " VALUES (:r, :f, :t, :o, 'active')"
                    ),
                    {"r": rid, "f": ids[path], "t": f"特典{order}", "o": order},
                )
            await session.commit()
            return rid

    async def test_all_roles_returned_in_stable_order(self) -> None:
        rid = await self._seed()
        async with self.factory() as session:
            sources = await ResourceRepository(session).export_sources([rid])
        self.assertEqual(
            [(s.role, s.path) for s in sources],
            [
                ("primary", "D:/lib/main.mkv"),
                ("episode", "D:/lib/e1.mkv"),
                ("episode", "D:/lib/e2.mkv"),
                ("extra", "D:/lib/x2.jpg"),
                ("extra", "D:/lib/x1.jpg"),
            ],
        )
        self.assertEqual([s.episode_number for s in sources if s.role == "episode"], [1, 2])
        self.assertEqual([s.ordinal for s in sources if s.role == "extra"], [0, 1])

    async def test_empty_ids_short_circuit(self) -> None:
        async with self.factory() as session:
            self.assertEqual(await ResourceRepository(session).export_sources([]), [])


class FakeReader:
    def __init__(self, sources: list[ExportSource]) -> None:
        self.sources = sources
        self.seen: list[list[int]] = []

    async def export_sources(self, resource_ids: list[int]) -> list[ExportSource]:
        self.seen.append(list(resource_ids))
        return [s for s in self.sources if s.resource_id in resource_ids]


class ExportCollectionTests(unittest.IsolatedAsyncioTestCase):
    """编排层：结果计数、目标目录校验、空合集。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.library = self.root / "lib"
        self.library.mkdir()
        self.target = self.root / "out"
        self.target.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write(self, name: str, payload: bytes) -> Path:
        path = self.library / name
        path.write_bytes(payload)
        return path

    async def test_exports_members_with_extra_and_episodes(self) -> None:
        main = self._write("main.mkv", b"m")
        ep = self._write("e1.mkv", b"e")
        extra = self._write("x.jpg", b"x")
        reader = FakeReader(
            [
                _source(1, FILE_ROLE_PRIMARY, str(main)),
                _source(1, FILE_ROLE_EPISODE, str(ep), season_number=1, episode_number=1),
                _source(2, FILE_ROLE_PRIMARY, str(extra)),
            ]
        )
        result = await export_collection(
            reader, [_member(1, "A"), _member(2, "B")], str(self.target)
        )
        self.assertEqual(reader.seen, [[1, 2]])
        self.assertEqual((result.exported, result.total, result.skipped), (3, 3, 0))
        self.assertEqual(
            sorted(p.name for p in self.target.iterdir()),
            ["001_A.mkv", "001_A_S01E001.mkv", "002_B.jpg"],
        )

    async def test_target_dir_missing_is_400(self) -> None:
        with self.assertRaises(AppError) as ctx:
            await export_collection(FakeReader([]), [_member(1)], str(self.root / "nope"))
        self.assertEqual(ctx.exception.status_code, 400)

    async def test_empty_collection_is_422(self) -> None:
        with self.assertRaises(AppError) as ctx:
            await export_collection(FakeReader([]), [], str(self.target))
        self.assertEqual(ctx.exception.status_code, 422)


class ExportProgressTests(unittest.TestCase):
    """进程内进度表：串行、取消、终态不被覆盖。"""

    def setUp(self) -> None:
        export_progress.forget(99)

    def tearDown(self) -> None:
        export_progress.forget(99)

    def test_second_begin_while_running_is_rejected(self) -> None:
        run = export_progress.begin(99, "D:/out")
        self.assertEqual(run.state, STATE_RUNNING)
        with self.assertRaises(ExportInProgress):
            export_progress.begin(99, "D:/out")
        export_progress.finish(run, STATE_DONE)
        again = export_progress.begin(99, "D:/out")
        self.assertEqual(again.state, STATE_RUNNING)

    def test_cancel_marks_run_and_finish_keeps_cancelled(self) -> None:
        run = export_progress.begin(99, "D:/out")
        export_progress.cancel(99)
        self.assertTrue(run.cancel_requested)
        export_progress.finish(run, STATE_DONE)
        self.assertEqual(run.state, STATE_CANCELLED)

    def test_percent(self) -> None:
        run = export_progress.begin(99, "D:/out")
        self.assertIsNone(run.percent())
        run.total, run.done = 4, 1
        self.assertEqual(run.percent(), 25.0)
        run.done = 9
        self.assertEqual(run.percent(), 100.0)


if __name__ == "__main__":
    unittest.main()
