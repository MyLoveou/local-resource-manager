"""游戏会话：启动/心跳/停止与时长统计。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api import game_sessions
from app.library.infrastructure.orm import FileRow, GameSessionRow, ResourceRow
from app.shared.db.migrations import migrate


class GameSessionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name).resolve() / "library.db"
        migrate_conn = sqlite3.connect(self.db_path)
        migrate_conn.row_factory = sqlite3.Row
        try:
            migrate(migrate_conn)
        finally:
            migrate_conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self.tmp.cleanup()

    async def _game(self) -> int:
        async with self.factory() as db:
            resource = ResourceRow(type="game", title="测试游戏")
            db.add(resource)
            await db.flush()
            db.add(
                FileRow(
                    resource_id=resource.id,
                    path=str(Path(self.tmp.name).resolve() / "game.exe"),
                    role="launch",
                    format="exe",
                    created_at="2026-01-01T00:00:00+00:00",
                )
            )
            await db.commit()
            return resource.id

    async def test_start_and_stop_records_duration(self) -> None:
        rid = await self._game()
        async with self.factory() as db:
            started = await game_sessions.start_game(rid, db)
            self.assertTrue(started.active)
            stopped = await game_sessions.stop_game(rid, db)
            self.assertFalse(stopped.active)
            self.assertIsNotNone(stopped.ended_at)
            stats = await game_sessions.game_stats(rid, db)
            self.assertEqual(stats.session_count, 1)

    async def test_heartbeat_closes_after_grace_when_process_gone(self) -> None:
        rid = await self._game()
        async with self.factory() as db:
            started = await game_sessions.start_game(rid, db, source="launch")
            row = await db.get(GameSessionRow, started.id)
            assert row is not None
            row.started_at = (datetime.now(UTC) - timedelta(minutes=6)).isoformat(
                timespec="seconds"
            )
            row.last_seen_at = (datetime.now(UTC) - timedelta(minutes=3)).isoformat(
                timespec="seconds"
            )
            await db.commit()

        async with self.factory() as db:
            with patch.object(game_sessions, "_process_running", return_value=False):
                closed = await game_sessions.heartbeat(rid, db)
            self.assertFalse(closed.active)
            self.assertGreaterEqual(closed.duration_seconds, 170)


    async def test_stats_expose_live_current_session_seconds(self) -> None:
        rid = await self._game()
        async with self.factory() as db:
            started = await game_sessions.start_game(rid, db, source="launch")
            self.assertEqual(started.source, "launch")
            row = await db.get(GameSessionRow, started.id)
            assert row is not None
            row.started_at = (datetime.now(UTC) - timedelta(seconds=125)).isoformat(
                timespec="seconds"
            )
            row.last_seen_at = datetime.now(UTC).isoformat(timespec="seconds")
            await db.commit()
        async with self.factory() as db:
            stats = await game_sessions.game_stats(rid, db)
        self.assertTrue(stats.active)
        self.assertGreaterEqual(stats.current_seconds, 120)
        self.assertEqual(stats.sessions[0].current_seconds, stats.current_seconds)

    async def test_poll_once_keeps_running_session_and_closes_stale_one(self) -> None:
        rid = await self._game()
        async with self.factory() as db:
            started = await game_sessions.start_game(rid, db, source="launch")
            row = await db.get(GameSessionRow, started.id)
            assert row is not None
            row.started_at = (datetime.now(UTC) - timedelta(minutes=6)).isoformat(
                timespec="seconds"
            )
            row.last_seen_at = (datetime.now(UTC) - timedelta(minutes=3)).isoformat(
                timespec="seconds"
            )
            await db.commit()
        async with self.factory() as db:
            with patch.object(game_sessions, "_process_running", return_value=False):
                closed = await game_sessions.poll_once(db)
            self.assertEqual(closed, 1)
            stats = await game_sessions.game_stats(rid, db)
            self.assertFalse(stats.active)
            self.assertGreaterEqual(stats.total_seconds, 170)

    async def test_poll_once_heartbeats_running_session(self) -> None:
        rid = await self._game()
        async with self.factory() as db:
            started = await game_sessions.start_game(rid, db, source="launch")
            row = await db.get(GameSessionRow, started.id)
            assert row is not None
            old = (datetime.now(UTC) - timedelta(minutes=5)).isoformat(timespec="seconds")
            row.started_at = old
            row.last_seen_at = old
            await db.commit()
        async with self.factory() as db:
            with patch.object(game_sessions, "_process_running", return_value=True):
                closed = await game_sessions.poll_once(db)
            self.assertEqual(closed, 0)
            stats = await game_sessions.game_stats(rid, db)
            self.assertTrue(stats.active)
            self.assertGreaterEqual(stats.current_seconds, 290)

    async def test_detect_external_starts_session_once(self) -> None:
        rid = await self._game()
        now = datetime.now(UTC)
        async with self.factory() as db:
            with patch.object(game_sessions, "_process_running", return_value=True):
                self.assertEqual(await game_sessions._detect_external(db, now), 1)
                self.assertEqual(await game_sessions._detect_external(db, now), 0)
            stats = await game_sessions.game_stats(rid, db)
        self.assertTrue(stats.active)
        self.assertEqual(stats.session_count, 1)

    async def test_start_game_reuses_session_after_concurrent_insert(self) -> None:
        """M5：先查后插撞上并发已插入的行时，IntegrityError 回退为复用开放会话。"""
        rid = await self._game()
        async with self.factory() as db:
            first = await game_sessions.start_game(rid, db)
        real_open = game_sessions._open_session
        calls = {"n": 0}

        async def racing_open(session, resource_id):
            calls["n"] += 1
            if calls["n"] == 1:
                return None
            return await real_open(session, resource_id)

        async with self.factory() as db:
            with patch.object(game_sessions, "_open_session", side_effect=racing_open):
                second = await game_sessions.start_game(rid, db)
            self.assertEqual(second.id, first.id)
            self.assertEqual(calls["n"], 2)
            rows = list(
                (
                    await db.execute(
                        select(GameSessionRow).where(GameSessionRow.ended_at.is_(None))
                    )
                ).scalars()
            )
            self.assertEqual(len(rows), 1)

    async def test_detect_external_survives_concurrent_open_session(self) -> None:
        """M5：外部启动检测的插入撞唯一索引时回滚跳过，不中断轮询。"""
        rid = await self._game()
        now = datetime.now(UTC)
        async with self.factory() as db:
            await game_sessions.start_game(rid, db)

        async def no_open_session(session, resource_id):
            return None

        async with self.factory() as db:
            with (
                patch.object(game_sessions, "_open_session", side_effect=no_open_session),
                patch.object(game_sessions, "_process_running", return_value=True),
            ):
                started = await game_sessions._detect_external(db, now)
            self.assertEqual(started, 0)
            stats = await game_sessions.game_stats(rid, db)
        self.assertTrue(stats.active)
        self.assertEqual(stats.session_count, 1)

    async def test_rejects_non_game(self) -> None:
        async with self.factory() as db:
            resource = ResourceRow(type="video", title="视频")
            db.add(resource)
            await db.commit()
            with self.assertRaises(HTTPException):
                await game_sessions.start_game(resource.id, db)

    def test_router_is_mounted_once_under_library(self) -> None:
        from app.main import app

        paths = app.openapi()["paths"]
        assert "/library/resources/{rid}/game-sessions" in paths
        assert "/library/library/resources/{rid}/game-sessions" not in paths
