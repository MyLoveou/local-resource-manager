"""游戏存档备份深度化：staging 恢复、异步任务/进度/取消、退出/定时自动备份、设置钳制。"""

from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import tempfile
import threading
import time
import unittest
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api import game_auto_backup, game_backup_engine, game_backup_jobs, game_sessions
from app.library.api.game_backup_engine import JobCancelled, restore_archive_staged
from app.library.api.game_backup_jobs import (
    GameBackupJobOut,
    clear_jobs,
    get_job,
)
from app.library.api.game_restore import _restore_archive, restore_game_save, start_game_restore_job
from app.library.api.game_saves import (
    _zip_paths,
    cancel_game_backup_job,
    get_game_backup_job,
    list_game_backup_jobs,
    list_game_saves,
    start_game_backup_job,
)
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.orm import GameSessionRow
from app.library.infrastructure.repositories import ResourceRepository
from app.settings.application.schemas import SystemSettingPatch
from app.settings.application.service import get_view, pathc_system_settings
from app.settings.domain.constants import KEY_SYSTEM
from app.settings.infrastructure.settings_repo import SettingsRepository
from app.shared.db.migrations import migrate


class GameBackupDepthBase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        clear_jobs()
        game_auto_backup.reset_interval_attempts()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        db = self.root / "t.db"
        conn = sqlite3.connect(db)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{db.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.backups_root = self.root / "backups"
        await self._set_system(
            backup_dir=str(self.backups_root),
            game_backup_keep=20,
            game_backup_interval_minutes=30,
        )
        self.saves = self.root / "saves"
        (self.saves / "slot1").mkdir(parents=True)
        self.save_file = self.saves / "slot1" / "save.dat"
        self.save_file.write_bytes(b"original")
        self.cfg = self.root / "settings.cfg"
        self.cfg.write_bytes(b"cfg-original")
        self.paths = [str(self.saves), str(self.cfg)]
        async with self.factory() as session:
            self.rid = await self._game(session, self.paths, auto_backup=True)
        self.backup_dir = self.backups_root / "game-saves" / str(self.rid)

    async def asyncTearDown(self) -> None:
        clear_jobs()
        game_auto_backup.reset_interval_attempts()
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _set_system(self, **updates: object) -> None:
        async with self.factory() as session:
            repo = SettingsRepository(session)
            stored = await repo.get_json(KEY_SYSTEM)
            stored.update(updates)
            await repo.put_json(KEY_SYSTEM, stored)

    async def _game(
        self,
        session,
        save_paths: list[str],
        *,
        auto_backup: bool = True,
        title: str = "测试游戏",
    ) -> int:
        resource = await ResourceRepository(session).create(
            Resource(
                type=ResourceType.GAME,
                title=title,
                status=ResourceStatus.ACTIVE,
                extra={"game": {"savePaths": save_paths, "autoBackup": auto_backup}},
            )
        )
        return int(resource.id)

    async def _backup(self, name: str = "20261219-000000-000000.zip") -> Path:
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        target = self.backup_dir / name
        _zip_paths(self.paths, target, resource_id=self.rid)
        return target

    async def _wait(
        self,
        job_id: str,
        *,
        rid: int | None = None,
        timeout: float = 15.0,
        phase: str | None = None,
    ) -> GameBackupJobOut:
        deadline = time.monotonic() + timeout
        while True:
            job = get_job(job_id, rid or self.rid)
            assert job is not None
            if job.state not in ("queued", "running"):
                return job
            if phase is not None and job.phase == phase and job.state == "running":
                return job
            if time.monotonic() > deadline:
                self.fail(f"任务超时：{job.state} {job.phase} {job.error}")
            await asyncio.sleep(0.02)

    def _leftovers(self) -> list[str]:
        return [item.name for item in self.root.iterdir() if ".restore-" in item.name]


class StagingRestoreTests(GameBackupDepthBase):
    async def test_mixed_paths_roundtrip_replaces_directory_snapshot(self) -> None:
        target = await self._backup()
        self.save_file.write_bytes(b"mutated")
        extra = self.saves / "added-after-backup.txt"
        extra.write_bytes(b"extra")
        self.cfg.write_bytes(b"changed")
        restored = _restore_archive(target, self.paths)
        self.assertEqual(restored, 2)
        self.assertEqual(self.save_file.read_bytes(), b"original")
        self.assertEqual(self.cfg.read_bytes(), b"cfg-original")
        self.assertFalse(extra.exists())
        self.assertEqual(self._leftovers(), [])

    async def test_second_replacement_failure_rolls_back_original_content(self) -> None:
        target = await self._backup()
        self.save_file.write_bytes(b"mutated")
        extra = self.saves / "keep-me.txt"
        extra.write_bytes(b"keep")
        self.cfg.write_bytes(b"changed")
        original_move = game_backup_engine._move
        cfg_resolved = self.cfg.resolve()

        def flaky_move(src: Path, dst: Path) -> None:
            if ".restore-stage-" in Path(src).name and Path(dst).resolve() == cfg_resolved:
                raise PermissionError("文件被其他程序占用")
            original_move(src, dst)

        with patch.object(game_backup_engine, "_move", side_effect=flaky_move):
            with self.assertRaises(OSError) as ctx:
                _restore_archive(target, self.paths)
        self.assertIn("已还原原存档", str(ctx.exception))
        self.assertEqual(self.save_file.read_bytes(), b"mutated")
        self.assertTrue(extra.exists())
        self.assertEqual(self.cfg.read_bytes(), b"changed")
        self.assertEqual(self._leftovers(), [])

    async def test_actual_bytes_limit_keeps_original_and_cleans_staging(self) -> None:
        target = await self._backup()
        self.save_file.write_bytes(b"mutated")
        self.cfg.write_bytes(b"changed")
        with self.assertRaises(ValueError) as ctx:
            restore_archive_staged(target, self.paths, max_files=20_000, max_bytes=4)
        self.assertIn("超过", str(ctx.exception))
        self.assertEqual(self.save_file.read_bytes(), b"mutated")
        self.assertEqual(self.cfg.read_bytes(), b"changed")
        self.assertEqual(self._leftovers(), [])

    async def test_cancel_during_extraction_keeps_original(self) -> None:
        target = await self._backup()
        self.save_file.write_bytes(b"mutated")
        cancel = threading.Event()

        def progress(phase: str, *values: int) -> None:
            if phase == "extracting" and values[2] > 0:
                cancel.set()

        with self.assertRaises(JobCancelled):
            restore_archive_staged(
                target, self.paths, max_files=20_000, max_bytes=2**31, progress=progress, cancel=cancel
            )
        self.assertEqual(self.save_file.read_bytes(), b"mutated")
        self.assertEqual(self.cfg.read_bytes(), b"cfg-original")
        self.assertEqual(self._leftovers(), [])

    async def test_overlapping_save_paths_rejected(self) -> None:
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        nested = self.saves / "slot1"
        target = self.backup_dir / "overlap.zip"
        _zip_paths([str(self.saves), str(nested)], target, resource_id=self.rid)
        with self.assertRaises(ValueError) as ctx:
            _restore_archive(target, [str(self.saves), str(nested)])
        self.assertIn("重叠", str(ctx.exception))
        self.assertEqual(self.save_file.read_bytes(), b"original")
        self.assertEqual(self._leftovers(), [])


class JobApiTests(GameBackupDepthBase):
    async def test_backup_job_succeeds_with_progress_and_listing(self) -> None:
        async with self.factory() as session:
            started = await start_game_backup_job(self.rid, session)
        self.assertIn(started.state, ("queued", "running"))
        job = await self._wait(started.id)
        self.assertEqual(job.state, "succeeded")
        self.assertEqual(job.phase, "done")
        self.assertIsNotNone(job.backup)
        self.assertEqual(job.processed_files, job.total_files)
        self.assertEqual(job.processed_files, 2)
        self.assertGreater(job.total_bytes, 0)
        self.assertEqual(job.processed_bytes, job.total_bytes)
        self.assertIsNone(job.error)
        assert job.backup is not None
        self.assertTrue((self.backup_dir / job.backup).is_file())
        self.assertEqual(list(self.backup_dir.glob("*.part")), [])
        async with self.factory() as session:
            listed = await list_game_backup_jobs(self.rid, 20, session)
            fetched = await get_game_backup_job(self.rid, job.id, session)
            saves = await list_game_saves(self.rid, session)
        self.assertEqual([item.id for item in listed.items], [job.id])
        self.assertEqual(fetched.id, job.id)
        self.assertEqual([item.name for item in saves.items], [job.backup])

    async def test_backup_job_cancel_removes_partial_archive(self) -> None:
        def slow_zip(paths, target, *, resource_id=None, progress=None, cancel=None):
            Path(target).write_bytes(b"partial")
            for _ in range(500):
                if cancel is not None and cancel.is_set():
                    raise JobCancelled()
                time.sleep(0.01)
            return 1

        with patch.object(game_backup_jobs, "zip_paths_progress", side_effect=slow_zip):
            async with self.factory() as session:
                started = await start_game_backup_job(self.rid, session)
                await self._wait(started.id, phase="scanning")
                cancelled = await cancel_game_backup_job(self.rid, started.id, session)
            self.assertTrue(cancelled.cancel_requested)
            job = await self._wait(started.id)
        self.assertEqual(job.state, "cancelled")
        self.assertTrue(job.cancel_requested)
        self.assertIsNone(job.error)
        self.assertIsNone(job.backup)
        self.assertEqual(list(self.backup_dir.glob("*")) if self.backup_dir.exists() else [], [])
        # 终态后重复取消幂等
        async with self.factory() as session:
            again = await cancel_game_backup_job(self.rid, started.id, session)
        self.assertEqual(again.state, "cancelled")

    async def test_restore_job_success_creates_pre_restore(self) -> None:
        target = await self._backup("20261219-010000-000000.zip")
        self.save_file.write_bytes(b"mutated")
        self.cfg.write_bytes(b"changed")
        async with self.factory() as session:
            started = await start_game_restore_job(self.rid, target.name, session)
        job = await self._wait(started.id)
        self.assertEqual(job.state, "succeeded", job.error)
        self.assertEqual(job.kind, "restore")
        self.assertEqual(job.restored_files, 2)
        self.assertEqual(job.processed_files, 2)
        self.assertEqual(job.backup, target.name)
        self.assertEqual(self.save_file.read_bytes(), b"original")
        self.assertEqual(self.cfg.read_bytes(), b"cfg-original")
        self.assertIsNotNone(job.pre_restore_backup)
        assert job.pre_restore_backup is not None
        pre = self.backup_dir / job.pre_restore_backup
        self.assertTrue(pre.name.startswith("pre-restore-"))
        with zipfile.ZipFile(pre) as archive:
            member = next(name for name in archive.namelist() if name.endswith("save.dat"))
            self.assertEqual(archive.read(member), b"mutated")
        self.assertEqual(self._leftovers(), [])
        self.assertEqual(list(self.backup_dir.glob("*.part")), [])

    async def test_restore_job_cancel_keeps_original_and_pre_restore(self) -> None:
        target = await self._backup("20261219-020000-000000.zip")
        self.save_file.write_bytes(b"mutated")

        def slow_restore(archive_path, save_paths, *, max_files, max_bytes, progress=None, cancel=None):
            if progress is not None:
                progress("extracting", 0, 1, 0, 8)
            for _ in range(500):
                if cancel is not None and cancel.is_set():
                    raise JobCancelled()
                time.sleep(0.01)
            return 1

        with patch.object(game_backup_jobs, "restore_archive_staged", side_effect=slow_restore):
            async with self.factory() as session:
                started = await start_game_restore_job(self.rid, target.name, session)
                await self._wait(started.id, phase="extracting")
                await cancel_game_backup_job(self.rid, started.id, session)
            job = await self._wait(started.id)
        self.assertEqual(job.state, "cancelled")
        self.assertTrue(job.cancel_requested)
        self.assertEqual(self.save_file.read_bytes(), b"mutated")
        self.assertIsNotNone(job.pre_restore_backup)
        assert job.pre_restore_backup is not None
        self.assertTrue((self.backup_dir / job.pre_restore_backup).is_file())
        self.assertEqual(list(self.backup_dir.glob("*.part")), [])
        self.assertEqual(self.save_file.read_bytes(), b"mutated")

    async def test_restore_job_limit_failure_keeps_original(self) -> None:
        target = await self._backup("20261219-030000-000000.zip")
        self.save_file.write_bytes(b"mutated")
        with patch("app.library.api.game_restore._MAX_BYTES", 4):
            async with self.factory() as session:
                started = await start_game_restore_job(self.rid, target.name, session)
            job = await self._wait(started.id)
        self.assertEqual(job.state, "failed")
        assert job.error is not None
        self.assertIn("恢复失败", job.error)
        self.assertIn("超过", job.error)
        self.assertEqual(self.save_file.read_bytes(), b"mutated")
        self.assertEqual(self.cfg.read_bytes(), b"cfg-original")
        self.assertIsNotNone(job.pre_restore_backup)
        assert job.pre_restore_backup is not None
        self.assertTrue((self.backup_dir / job.pre_restore_backup).is_file())
        self.assertEqual(self._leftovers(), [])
        async with self.factory() as session:
            listed = await list_game_backup_jobs(self.rid, 20, session)
        self.assertEqual(listed.items[0].state, "failed")
        self.assertEqual(listed.items[0].error, job.error)

    async def test_restore_job_rejects_running_game(self) -> None:
        target = await self._backup()
        with patch(
            "app.library.api.game_restore.has_active_session",
            new=AsyncMock(return_value=True),
        ):
            async with self.factory() as session:
                with self.assertRaises(HTTPException) as ctx:
                    await start_game_restore_job(self.rid, target.name, session)
        self.assertEqual(ctx.exception.status_code, 409)

    async def test_conflict_rejects_second_job_and_sync_calls(self) -> None:
        release = threading.Event()

        def gated(paths, target, *, resource_id=None, progress=None, cancel=None):
            Path(target).write_bytes(b"zip")
            release.wait(5)
            if cancel is not None and cancel.is_set():
                raise JobCancelled()
            return 1

        try:
            with patch.object(game_backup_jobs, "zip_paths_progress", side_effect=gated):
                async with self.factory() as session:
                    first = await start_game_backup_job(self.rid, session)
                    with self.assertRaises(HTTPException) as ctx:
                        await start_game_backup_job(self.rid, session)
                    self.assertEqual(ctx.exception.status_code, 409)
                    with self.assertRaises(HTTPException) as restore_ctx:
                        await restore_game_save(self.rid, "x.zip", session)
                    self.assertEqual(restore_ctx.exception.status_code, 409)
                release.set()
                job = await self._wait(first.id)
            self.assertEqual(job.state, "succeeded")
        finally:
            release.set()

    async def test_jobs_require_game_and_existing_job(self) -> None:
        async with self.factory() as session:
            with self.assertRaises(HTTPException) as missing:
                await get_game_backup_job(self.rid, "nope", session)
            self.assertEqual(missing.exception.status_code, 404)
            with self.assertRaises(HTTPException) as missing_cancel:
                await cancel_game_backup_job(self.rid, "nope", session)
            self.assertEqual(missing_cancel.exception.status_code, 404)


    def test_job_routes_mounted_once_under_library(self) -> None:
        from app.main import app

        paths = app.openapi()["paths"]
        for path in (
            "/library/resources/{resource_id}/game-saves/backup-jobs",
            "/library/resources/{resource_id}/game-saves/{name}/restore-jobs",
            "/library/resources/{resource_id}/game-backup-jobs",
            "/library/resources/{resource_id}/game-backup-jobs/{job_id}",
            "/library/resources/{resource_id}/game-backup-jobs/{job_id}/cancel",
        ):
            self.assertIn(path, paths)
        self.assertNotIn("/library/library/resources/{resource_id}/game-backup-jobs", paths)


class AutoBackupTests(GameBackupDepthBase):
    async def _open_launch_session(self, rid: int | None = None, minutes: int = 5) -> int:
        async with self.factory() as session:
            started = await game_sessions.start_game(rid or self.rid, session, source="launch")
            row = await session.get(GameSessionRow, started.id)
            assert row is not None
            row.started_at = (datetime.now(UTC) - timedelta(minutes=minutes + 3)).isoformat(
                timespec="seconds"
            )
            row.last_seen_at = (datetime.now(UTC) - timedelta(minutes=minutes)).isoformat(
                timespec="seconds"
            )
            await session.commit()
        return started.id

    async def test_exit_after_monitor_tick_creates_auto_exit_and_prunes(self) -> None:
        await self._set_system(game_backup_keep=2)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        base = 1_600_000_000_000_000_000
        for offset, name in enumerate(("auto-0000.zip", "auto-0001.zip", "auto-0002.zip")):
            item = self.backup_dir / name
            item.write_bytes(b"old-auto")
            stamp = base + offset * 1_000_000_000
            os.utime(item, ns=(stamp, stamp))
        manual = self.backup_dir / "20260101-000000-000000.zip"
        manual.write_bytes(b"manual")
        pre = self.backup_dir / "pre-restore-20260101-000000-000000.zip"
        pre.write_bytes(b"pre")
        await self._open_launch_session()
        with patch.object(game_sessions, "_process_running", return_value=False):
            await game_sessions.monitor_tick(self.factory)
        async with self.factory() as session:
            listed = await list_game_backup_jobs(self.rid, 20, session)
        exit_jobs = [item for item in listed.items if item.trigger == "exit"]
        self.assertEqual(len(exit_jobs), 1)
        job = await self._wait(exit_jobs[0].id)
        self.assertEqual(job.state, "succeeded", job.error)
        self.assertEqual(job.kind, "auto")
        assert job.backup is not None
        self.assertTrue(job.backup.startswith("auto-exit-"))
        self.assertTrue((self.backup_dir / job.backup).is_file())
        self.assertEqual(len(list(self.backup_dir.glob("auto-*.zip"))), 2)
        self.assertTrue(manual.exists())
        self.assertTrue(pre.exists())
        self.assertEqual(self._leftovers(), [])

    async def test_exit_auto_backup_failure_is_recorded(self) -> None:
        empty = self.root / "empty-saves"
        empty.mkdir()
        async with self.factory() as session:
            rid = await self._game(session, [str(empty)], auto_backup=True, title="空存档")
        await self._open_launch_session(rid)
        with patch.object(game_sessions, "_process_running", return_value=False):
            await game_sessions.monitor_tick(self.factory)
        async with self.factory() as session:
            listed = await list_game_backup_jobs(rid, 20, session)
        jobs = [item for item in listed.items if item.trigger == "exit"]
        self.assertEqual(len(jobs), 1)
        job = await self._wait(jobs[0].id, rid=rid)
        self.assertEqual(job.state, "failed")
        assert job.error is not None
        self.assertIn("没有", job.error)
        self.assertEqual(list((self.backups_root / "game-saves" / str(rid)).glob("*.zip")), [])
        self.assertFalse((self.backups_root / "game-saves" / str(rid) / "auto-exit").exists())

    async def test_exit_skips_when_auto_backup_disabled(self) -> None:
        async with self.factory() as session:
            rid = await self._game(session, self.paths, auto_backup=False, title="关闭")
        await self._open_launch_session(rid)
        with patch.object(game_sessions, "_process_running", return_value=False):
            await game_sessions.monitor_tick(self.factory)
        async with self.factory() as session:
            listed = await list_game_backup_jobs(rid, 20, session)
        self.assertEqual(listed.items, [])
        self.assertFalse((self.backups_root / "game-saves" / str(rid)).exists())

    async def test_interval_due_only_after_configured_gap_and_zero_disables(self) -> None:
        async with self.factory() as session:
            await game_sessions.start_game(self.rid, session, source="launch")
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        recent = self.backup_dir / "auto-0009.zip"
        recent.write_bytes(b"recent")
        base = time.time()
        os.utime(recent, (base, base))
        self.assertEqual(await game_auto_backup.auto_backup_interval_tick(self.factory, now=base + 60), [])
        started = await game_auto_backup.auto_backup_interval_tick(self.factory, now=base + 30 * 60 + 5)
        self.assertEqual(len(started), 1)
        job = await self._wait(started[0])
        self.assertEqual(job.state, "succeeded", job.error)
        self.assertEqual(job.trigger, "interval")
        assert job.backup is not None
        self.assertTrue(job.backup.startswith("auto-interval-"))
        self.assertEqual(
            await game_auto_backup.auto_backup_interval_tick(self.factory, now=time.time()), []
        )
        # interval=0 关闭定时
        await self._set_system(game_backup_interval_minutes=0)
        self.assertEqual(
            await game_auto_backup.auto_backup_interval_tick(self.factory, now=base + 99999), []
        )

    async def test_interval_skips_auto_backup_disabled_game(self) -> None:
        async with self.factory() as session:
            rid = await self._game(session, self.paths, auto_backup=False, title="关闭")
            await game_sessions.start_game(rid, session, source="launch")
        self.assertEqual(await game_auto_backup.auto_backup_interval_tick(self.factory, now=time.time()), [])
        async with self.factory() as session:
            listed = await list_game_backup_jobs(rid, 20, session)
        self.assertEqual(listed.items, [])

    async def test_interval_not_repeated_while_backup_active(self) -> None:
        async with self.factory() as session:
            await game_sessions.start_game(self.rid, session, source="launch")
        release = threading.Event()

        def gated(paths, target, *, resource_id=None, progress=None, cancel=None):
            Path(target).write_bytes(b"zip")
            release.wait(5)
            if cancel is not None and cancel.is_set():
                raise JobCancelled()
            return 1

        try:
            with patch.object(game_backup_jobs, "zip_paths_progress", side_effect=gated):
                base = time.time()
                first = await game_auto_backup.auto_backup_interval_tick(self.factory, now=base)
                self.assertEqual(len(first), 1)
                second = await game_auto_backup.auto_backup_interval_tick(
                    self.factory, now=base + 7200
                )
                self.assertEqual(second, [])
                async with self.factory() as session:
                    listed = await list_game_backup_jobs(self.rid, 20, session)
                self.assertEqual(len(listed.items), 1)
                release.set()
                job = await self._wait(first[0])
            self.assertEqual(job.state, "succeeded", job.error)
        finally:
            release.set()

    async def test_poll_once_calls_on_closed_callback(self) -> None:
        rid = self.rid
        await self._open_launch_session()
        seen: list[int] = []

        async def remember(resource_id: int) -> None:
            seen.append(resource_id)

        async with self.factory() as session:
            with patch.object(game_sessions, "_process_running", return_value=False):
                closed = await game_sessions.poll_once(session, on_closed=remember)
        self.assertEqual(closed, 1)
        self.assertEqual(seen, [rid])


class SettingsTests(GameBackupDepthBase):
    async def test_patch_clamps_and_path_patch_preserves_game_settings(self) -> None:
        async with self.factory() as session:
            view = await pathc_system_settings(
                session,
                SystemSettingPatch(game_backup_keep=9999, game_backup_interval_minutes=-5),
                self.root / "t.db",
                "test",
            )
        self.assertEqual(view.system.game_backup_keep, 100)
        self.assertEqual(view.system.game_backup_interval_minutes, 0)
        async with self.factory() as session:
            after = await pathc_system_settings(
                session,
                SystemSettingPatch(backup_dir=str(self.root / "bak2")),
                self.root / "t.db",
                "test",
            )
        self.assertEqual(after.system.game_backup_keep, 100)
        self.assertEqual(after.system.game_backup_interval_minutes, 0)
        self.assertEqual(after.system.backup_dir, str((self.root / "bak2").resolve()))

    async def test_corrupt_stored_values_fall_back_to_defaults(self) -> None:
        await self._set_system(game_backup_keep="abc", game_backup_interval_minutes=True)
        async with self.factory() as session:
            view = await get_view(session, self.root / "t.db", "test")
        self.assertEqual(view.system.game_backup_keep, 20)
        self.assertEqual(view.system.game_backup_interval_minutes, 30)

    async def test_defaults_when_missing(self) -> None:
        async with self.factory() as session:
            await SettingsRepository(session).put_json(KEY_SYSTEM, {"backup_dir": str(self.backups_root)})
            view = await get_view(session, self.root / "t.db", "test")
        self.assertEqual(view.system.game_backup_keep, 20)
        self.assertEqual(view.system.game_backup_interval_minutes, 30)


if __name__ == "__main__":
    unittest.main()
