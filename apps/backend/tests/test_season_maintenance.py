"""合并/拆分季。"""

from __future__ import annotations

from sqlalchemy import text

from app.library.api.episode_edit import NewEpisode, append_episode
from app.library.api.season_maintenance import SeasonMerge, SeasonSplit, merge_seasons, split_season
from tests.episode_edit_support import EpisodeEditTestBase


class SeasonMaintenanceTests(EpisodeEditTestBase):
    async def _episode(self, rid: int, season: int, episode: int) -> int:
        source = self._video(f"s{season}e{episode}.mp4", f"{season}-{episode}".encode())
        async with self.factory() as session:
            created = await append_episode(
                rid, NewEpisode(path=str(source), season=season, episode=episode), session
            )
        return int(created['id'])

    async def _slots(self, rid: int) -> list[tuple[int, int]]:
        async with self.factory() as session:
            rows = (
                await session.execute(
                    text(
                        """SELECT s.season_number, e.episode_number FROM episodes e
                        JOIN seasons s ON s.id=e.season_id WHERE s.resource_id=:rid
                        ORDER BY s.season_number, e.episode_number"""
                    ),
                    {'rid': rid},
                )
            ).all()
        return [(int(row[0]), int(row[1])) for row in rows]

    async def test_merge_moves_episodes_and_drops_source(self) -> None:
        rid = await self._series()
        await self._episode(rid, 1, 1)
        await self._episode(rid, 2, 2)
        async with self.factory() as session:
            result = await merge_seasons(rid, SeasonMerge(source=2, target=1), session)
        self.assertEqual(result['moved'], 1)
        self.assertEqual(await self._slots(rid), [(1, 1), (1, 2)])

    async def test_merge_rejects_conflicting_numbers(self) -> None:
        rid = await self._series()
        await self._episode(rid, 1, 1)
        await self._episode(rid, 2, 1)
        async with self.factory() as session:
            with self.assertRaises(Exception) as conflict:
                await merge_seasons(rid, SeasonMerge(source=2, target=1), session)
        self.assertEqual(getattr(conflict.exception, 'status_code', None), 409)

    async def test_split_moves_tail_into_new_season(self) -> None:
        rid = await self._series()
        await self._episode(rid, 1, 1)
        await self._episode(rid, 1, 2)
        await self._episode(rid, 1, 3)
        async with self.factory() as session:
            result = await split_season(
                rid, SeasonSplit(season=1, from_episode=2, target=2), session
            )
        self.assertEqual(result['moved'], 2)
        self.assertEqual(await self._slots(rid), [(1, 1), (2, 2), (2, 3)])

    async def test_split_rejects_target_conflict(self) -> None:
        rid = await self._series()
        await self._episode(rid, 1, 1)
        await self._episode(rid, 1, 2)
        await self._episode(rid, 2, 2)
        async with self.factory() as session:
            with self.assertRaises(Exception) as conflict:
                await split_season(rid, SeasonSplit(season=1, from_episode=2, target=2), session)
        self.assertEqual(getattr(conflict.exception, 'status_code', None), 409)
