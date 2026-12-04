"""入库后追加 / 移除剧集。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.shared.config as config
from app.library.api.episode_edit import NewEpisode, append_episode, remove_episode
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate


class EpisodeEditTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.db_path = self.root / "t.db"
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self._patch = patch.object(config.settings, "db_path", self.db_path)
        self._patch.start()

    async def asyncTearDown(self) -> None:
        self._patch.stop()
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _series(self) -> int:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=ResourceType.ANIME, title="作品", status=ResourceStatus.ACTIVE)
            )
            await session.commit()
            assert resource.id is not None
            return resource.id

    def _video(self, name: str, payload: bytes) -> Path:
        path = self.root / name
        path.write_bytes(payload)
        return path

    async def test_append_creates_season_file_and_episode(self) -> None:
        rid = await self._series()
        source = self._video("S01E01.mp4", b"episode-one")
        async with self.factory() as session:
            result = await append_episode(rid, NewEpisode(path=str(source), season=1, episode=1), session)
        async with self.factory() as session:
            row = (
                await session.execute(
                    text(
                        """SELECT e.episode_number, f.path, f.role, s.season_number
                        FROM episodes e JOIN files f ON f.id=e.file_id
                        JOIN seasons s ON s.id=e.season_id WHERE s.resource_id=:rid"""
                    ),
                    {"rid": rid},
                )
            ).first()
        assert row is not None
        self.assertEqual(row[0], 1)
        self.assertEqual(row[3], 1)
        self.assertEqual(row[2], "primary")
        self.assertTrue(Path(row[1]).is_file())
        self.assertGreater(result["id"], 0)

    async def test_append_rejects_duplicate_file_and_slot(self) -> None:
        rid = await self._series()
        first = self._video("a.mp4", b"same-bytes")
        async with self.factory() as session:
            await append_episode(rid, NewEpisode(path=str(first), season=1, episode=1), session)
        async with self.factory() as session:
            with self.assertRaises(Exception) as duplicate:
                await append_episode(rid, NewEpisode(path=str(first), season=1, episode=2), session)
        self.assertEqual(getattr(duplicate.exception, "status_code", None), 409)

        second = self._video("b.mp4", b"other-bytes")
        async with self.factory() as session:
            with self.assertRaises(Exception) as slot:
                await append_episode(rid, NewEpisode(path=str(second), season=1, episode=1), session)
        self.assertEqual(getattr(slot.exception, "status_code", None), 409)

    async def test_remove_deletes_rows_and_promotes_next_file(self) -> None:
        rid = await self._series()
        for number, payload in ((1, b"one"), (2, b"two")):
            source = self._video(f"e{number}.mp4", payload)
            async with self.factory() as session:
                await append_episode(rid, NewEpisode(path=str(source), season=1, episode=number), session)
        async with self.factory() as session:
            episode_id = await session.scalar(
                text(
                    """SELECT e.id FROM episodes e JOIN seasons s ON s.id=e.season_id
                    WHERE s.resource_id=:rid AND e.episode_number=1"""
                ),
                {"rid": rid},
            )
        async with self.factory() as session:
            await remove_episode(rid, int(episode_id), session)
        async with self.factory() as session:
            remaining = await session.scalar(
                text("SELECT COUNT(*) FROM episodes e JOIN seasons s ON s.id=e.season_id WHERE s.resource_id=:rid"),
                {"rid": rid},
            )
            primary = await session.scalar(
                text("SELECT COUNT(*) FROM files WHERE resource_id=:rid AND role='primary'"),
                {"rid": rid},
            )
        self.assertEqual(remaining, 1)
        self.assertEqual(primary, 1)

    async def test_append_requires_series_type(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=ResourceType.VIDEO, title="单片", status=ResourceStatus.ACTIVE)
            )
            await session.commit()
        source = self._video("movie.mp4", b"movie")
        async with self.factory() as session:
            with self.assertRaises(Exception) as error:
                await append_episode(resource.id, NewEpisode(path=str(source), season=1, episode=1), session)
        self.assertEqual(getattr(error.exception, "status_code", None), 404)
