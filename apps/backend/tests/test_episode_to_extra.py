"""把剧集转为特典：保留文件、清字幕、挡备选版本。"""

from __future__ import annotations

import unittest
from pathlib import Path

from sqlalchemy import text

from app.library.api.episode_edit import ExtraIds, NewEpisode, append_episode, move_episodes_to_extras
from app.library.infrastructure.repositories import ResourceRepository
from tests.episode_edit_support import EpisodeEditTestBase


class MoveEpisodeToExtraTests(EpisodeEditTestBase, unittest.IsolatedAsyncioTestCase):
    async def _new_episode(self, rid: int, *, with_subtitle: bool = False) -> tuple[dict, Path | None]:
        file = self._video("S01E01.mp4", b"episode-one")
        async with self.factory() as session:
            await append_episode(rid, NewEpisode(path=str(file), season=1, episode=1), session)
        episode = await super()._episode(rid, 1, 1)
        subtitle = None
        if with_subtitle:
            _, subtitle = await self._add_episode_assets(rid, episode)
        return episode, subtitle

    async def test_moves_episode_to_extra_and_keeps_file(self) -> None:
        rid = await self._series()
        episode, _ = await self._new_episode(rid)
        async with self.factory() as session:
            result = await move_episodes_to_extras(rid, ExtraIds(ids=[episode["eid"]]), session)
        self.assertEqual(result, {"count": 1})
        async with self.factory() as session:
            extra = (
                await session.execute(
                    text("SELECT file_id, title, status FROM extras WHERE resource_id=:rid"), {"rid": rid}
                )
            ).first()
            remaining = await session.scalar(
                text("SELECT COUNT(*) FROM episodes e JOIN seasons s ON s.id=e.season_id WHERE s.resource_id=:rid"),
                {"rid": rid},
            )
        self.assertEqual(extra.file_id, episode["file_id"])
        self.assertEqual(extra.title, "第1集")
        self.assertEqual(int(remaining), 0)

    async def test_clears_subtitle_tracks(self) -> None:
        rid = await self._series()
        episode, subtitle = await self._new_episode(rid, with_subtitle=True)
        async with self.factory() as session:
            await move_episodes_to_extras(rid, ExtraIds(ids=[episode["eid"]]), session)
        async with self.factory() as session:
            tracks = await session.scalar(
                text("SELECT COUNT(*) FROM subtitle_tracks WHERE episode_id=:eid"), {"eid": episode["eid"]}
            )
        self.assertEqual(int(tracks), 0)
        assert subtitle is not None
        self.assertFalse(subtitle.exists())

    async def test_rejects_episode_with_versions(self) -> None:
        rid = await self._series()
        episode, _ = await self._new_episode(rid)
        async with self.factory() as session:
            repo = ResourceRepository(session)
            backup = await repo.add_file(
                rid, path=str(self._video("backup.mkv", b"backup")), sha256=None,
                size=3, format_="mkv", role="episode", commit=False,
            )
            await session.execute(
                text("INSERT INTO episode_files (episode_id, file_id, label) VALUES (:eid, :fid, 'HEVC')"),
                {"eid": episode["eid"], "fid": backup.id},
            )
            await session.commit()
            with self.assertRaises(Exception) as ctx:
                await move_episodes_to_extras(rid, ExtraIds(ids=[episode["eid"]]), session)
        self.assertEqual(getattr(ctx.exception, "status_code", None), 409)
