"""同一集多版本：添加、切换默认、移除。"""

from __future__ import annotations

import unittest

from sqlalchemy import text

from app.library.api.episode_edit import NewEpisode, append_episode
from app.library.api.episode_files import (
    AddVersion,
    add_episode_file,
    list_episode_files,
    remove_episode_file,
    set_default_episode_file,
)
from app.library.infrastructure.repositories import ResourceRepository
from tests.episode_edit_support import EpisodeEditTestBase


class EpisodeFileTests(EpisodeEditTestBase, unittest.IsolatedAsyncioTestCase):
    async def _episode_with_second_file(self) -> tuple[int, int, int]:
        rid = await self._series()
        first = self._video("S01E01.mp4", b"version-one")
        async with self.factory() as session:
            await append_episode(rid, NewEpisode(path=str(first), season=1, episode=1), session)
        episode = await self._episode(rid, 1, 1)
        second = self._video("S01E01.remux.mkv", b"version-two")
        async with self.factory() as session:
            repo = ResourceRepository(session)
            row = await repo.add_file(
                rid,
                path=str(second),
                sha256=None,
                size=second.stat().st_size,
                format_="mkv",
                role="episode",
                commit=True,
            )
        return rid, int(episode["eid"]), int(row.id)

    async def test_add_list_and_default_switch(self) -> None:
        rid, eid, fid = await self._episode_with_second_file()
        async with self.factory() as session:
            versions = await list_episode_files(rid, eid, session)
            self.assertEqual(len(versions), 1)
            self.assertTrue(versions[0].is_default)
            versions = await add_episode_file(rid, eid, AddVersion(file_id=fid, label="REMUX"), session)
            self.assertEqual(len(versions), 2)
            self.assertFalse(versions[1].is_default)
            self.assertEqual(versions[1].label, "REMUX")

            versions = await set_default_episode_file(rid, eid, fid, session)
            self.assertEqual(versions[0].file_id, fid)
            self.assertTrue(versions[0].is_default)
            self.assertEqual(versions[1].label, "旧主版本")

        async with self.factory() as session:
            current = await session.scalar(text("SELECT file_id FROM episodes WHERE id=:eid"), {"eid": eid})
            self.assertEqual(current, fid)

    async def test_reject_duplicate_and_remove(self) -> None:
        rid, eid, fid = await self._episode_with_second_file()
        async with self.factory() as session:
            await add_episode_file(rid, eid, AddVersion(file_id=fid), session)
            with self.assertRaises(Exception) as duplicate:
                await add_episode_file(rid, eid, AddVersion(file_id=fid), session)
            self.assertEqual(getattr(duplicate.exception, "status_code", None), 409)

            versions = await remove_episode_file(rid, eid, fid, session)
            self.assertEqual(len(versions), 1)
            with self.assertRaises(Exception) as missing:
                await remove_episode_file(rid, eid, fid, session)
            self.assertEqual(getattr(missing.exception, "status_code", None), 404)

    async def test_cannot_remove_default(self) -> None:
        rid, eid, _ = await self._episode_with_second_file()
        episode = await self._episode(rid, 1, 1)
        async with self.factory() as session:
            with self.assertRaises(Exception) as denied:
                await remove_episode_file(rid, eid, int(episode["file_id"]), session)
            self.assertEqual(getattr(denied.exception, "status_code", None), 409)


if __name__ == "__main__":
    unittest.main()
