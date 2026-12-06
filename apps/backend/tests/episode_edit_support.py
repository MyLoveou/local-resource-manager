"""剧集维护测试公共基类：临时库、样片与常用断言。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.shared.config as config
from app.library.api.episode_edit import (
    EpisodeUpdate,
    ReplaceFile,
    replace_episode_file,
    update_episode,
)
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate


class EpisodeEditTestBase(unittest.IsolatedAsyncioTestCase):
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
        self._settings_patch = patch.object(config.settings, "db_path", self.db_path)
        self._settings_patch.start()

    async def asyncTearDown(self) -> None:
        self._settings_patch.stop()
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
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return path

    @property
    def store(self) -> Path:
        return self.root / "library"

    def _tree(self) -> list[str]:
        if not self.store.exists():
            return []
        return sorted(p.relative_to(self.store).as_posix() for p in self.store.rglob("*") if p.is_file())

    async def _episode(self, rid: int, season: int, episode: int) -> dict:
        async with self.factory() as session:
            row = (
                await session.execute(
                    text(
                        """SELECT e.id AS eid, e.file_id, e.cover_file_id, f.path AS video_path, f.role
                        FROM episodes e JOIN files f ON f.id=e.file_id
                        JOIN seasons s ON s.id=e.season_id
                        WHERE s.resource_id=:rid AND s.season_number=:season
                          AND e.episode_number=:episode"""
                    ),
                    {"rid": rid, "season": season, "episode": episode},
                )
            ).first()
        assert row is not None
        return dict(row._mapping)

    async def _add_episode_assets(self, rid: int, episode) -> tuple[Path, Path]:
        """给一集补集封面、集字幕与播放进度，返回 (封面路径, 字幕路径)。"""
        eid = int(episode["eid"])
        video = Path(str(episode["video_path"]))
        cover = video.parent / f"ep{eid:02d}-cover.jpg"
        cover.write_bytes(b"cover")
        subtitle = video.parent / "subs" / f"ep{eid:02d}.ass"
        subtitle.parent.mkdir(parents=True, exist_ok=True)
        subtitle.write_bytes(b"subtitle")
        async with self.factory() as session:
            repo = ResourceRepository(session)
            cover_row = await repo.add_file(
                rid, path=str(cover), sha256=None, size=cover.stat().st_size,
                format_="jpg", role="episode_cover", commit=False,
            )
            subtitle_row = await repo.add_file(
                rid, path=str(subtitle), sha256=None, size=subtitle.stat().st_size,
                format_="ass", role="subtitle", commit=False,
            )
            await session.execute(
                text("UPDATE episodes SET cover_file_id=:fid WHERE id=:eid"),
                {"fid": cover_row.id, "eid": eid},
            )
            await session.execute(
                text(
                    "INSERT INTO subtitle_tracks (resource_id, file_id, episode_id) "
                    "VALUES (:rid, :fid, :eid)"
                ),
                {"rid": rid, "fid": subtitle_row.id, "eid": eid},
            )
            await session.execute(
                text(
                    "INSERT INTO playback_progress (file_id, resource_id, position) "
                    "VALUES (:fid, :rid, 12.5)"
                ),
                {"fid": episode["file_id"], "rid": rid},
            )
            await session.commit()
        return cover, subtitle

    async def _count(self, sql: str, params: dict) -> int:
        async with self.factory() as session:
            return int(await session.scalar(text(sql), params) or 0)

    async def _apply_update(self, rid: int, eid: int, **fields) -> dict:
        async with self.factory() as session:
            return await update_episode(rid, eid, EpisodeUpdate(**fields), session)

    async def _apply_replace(self, rid: int, eid: int, path: Path | str) -> dict:
        async with self.factory() as session:
            return await replace_episode_file(rid, eid, ReplaceFile(path=str(path)), session)

    async def _expect_status(self, coro, status: int) -> None:
        """断言接口抛出的 HTTPException 状态码。"""
        with self.assertRaises(Exception) as ctx:
            await coro
        self.assertEqual(getattr(ctx.exception, "status_code", None), status, str(ctx.exception))
