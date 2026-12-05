"""批量调整剧集的季/集号。"""

from __future__ import annotations

from sqlalchemy import text

from app.library.api.episode_edit import (
    BatchSlot,
    BatchUpdate,
    NewEpisode,
    append_episode,
    batch_update_episodes,
)
from tests.episode_edit_support import EpisodeEditTestBase


class EpisodeBatchTests(EpisodeEditTestBase):
    async def _episode(self, rid: int, season: int, episode: int) -> int:
        source = self._video(f"e{season}-{episode}.mp4", f"{season}-{episode}".encode())
        async with self.factory() as session:
            result = await append_episode(
                rid, NewEpisode(path=str(source), season=season, episode=episode), session
            )
        return int(result["id"])

    async def _slots(self, rid: int) -> list[tuple[int, int]]:
        async with self.factory() as session:
            rows = (
                await session.execute(
                    text(
                        """SELECT s.season_number, e.episode_number FROM episodes e
                        JOIN seasons s ON s.id=e.season_id WHERE s.resource_id=:rid
                        ORDER BY s.season_number, e.episode_number"""
                    ),
                    {"rid": rid},
                )
            ).all()
        return [(int(row[0]), int(row[1])) for row in rows]

    async def test_batch_moves_and_creates_season(self) -> None:
        rid = await self._series()
        first = await self._episode(rid, 1, 1)
        second = await self._episode(rid, 1, 2)
        async with self.factory() as session:
            result = await batch_update_episodes(
                rid,
                BatchUpdate(
                    items=[
                        BatchSlot(id=first, season=2, episode=1),
                        BatchSlot(id=second, season=2, episode=2),
                    ]
                ),
                session,
            )
        self.assertEqual(len(result["updated"]), 2)
        self.assertEqual(await self._slots(rid), [(2, 1), (2, 2)])

    async def test_batch_can_swap_episode_numbers(self) -> None:
        rid = await self._series()
        first = await self._episode(rid, 1, 1)
        second = await self._episode(rid, 1, 2)
        async with self.factory() as session:
            await batch_update_episodes(
                rid,
                BatchUpdate(
                    items=[
                        BatchSlot(id=first, season=1, episode=2),
                        BatchSlot(id=second, season=1, episode=1),
                    ]
                ),
                session,
            )
        async with self.factory() as session:
            rows = (
                await session.execute(
                    text("""SELECT e.id, e.episode_number FROM episodes e
                        JOIN seasons s ON s.id=e.season_id WHERE s.resource_id=:rid"""),
                    {"rid": rid},
                )
            ).all()
        numbers = {int(row[0]): int(row[1]) for row in rows}
        self.assertEqual(numbers[first], 2)
        self.assertEqual(numbers[second], 1)

    async def test_batch_rejects_duplicate_and_occupied_targets(self) -> None:
        rid = await self._series()
        first = await self._episode(rid, 1, 1)
        second = await self._episode(rid, 1, 2)
        async with self.factory() as session:
            with self.assertRaises(Exception) as duplicate:
                await batch_update_episodes(
                    rid,
                    BatchUpdate(
                        items=[
                            BatchSlot(id=first, season=1, episode=3),
                            BatchSlot(id=second, season=1, episode=3),
                        ]
                    ),
                    session,
                )
        self.assertEqual(getattr(duplicate.exception, "status_code", None), 409)
        async with self.factory() as session:
            with self.assertRaises(Exception) as occupied:
                await batch_update_episodes(
                    rid,
                    BatchUpdate(items=[BatchSlot(id=first, season=1, episode=2)]),
                    session,
                )
        self.assertEqual(getattr(occupied.exception, "status_code", None), 409)

    async def test_batch_rejects_episode_of_another_resource(self) -> None:
        first = await self._series()
        second = await self._series()
        foreign = await self._episode(second, 1, 1)
        async with self.factory() as session:
            with self.assertRaises(Exception) as missing:
                await batch_update_episodes(
                    first,
                    BatchUpdate(items=[BatchSlot(id=foreign, season=1, episode=1)]),
                    session,
                )
        self.assertEqual(getattr(missing.exception, "status_code", None), 404)
