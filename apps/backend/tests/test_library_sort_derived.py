"""文件/集数派生排序预聚合回归（04 数据层 M2 残余）。

对每个派生排序键，用 Python 参照值逐条核对：
- 预聚合 LEFT JOIN 的结果与旧标量 SUM/MAX/COUNT 子查询一致（含多文件、并列、NULL/0）；
- NULL 永远排最后；同一排序值按资源 id 同方向打破并列；
- 数字/字符串游标 keyset 翻页覆盖全量、无重复无遗漏（含跨入 __null__ 段）。
"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.application.schemas import ResourceSortField
from app.library.application.use_cases import LibraryQueryService
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.orm import EpisodeRow, SeasonRow
from app.library.infrastructure.repositories import ResourceRepository, TaskSummaryRepository
from app.shared.db.migrations import migrate


class DerivedSortPreaggregationTests(unittest.IsolatedAsyncioTestCase):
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

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    def _svc(self, session) -> LibraryQueryService:
        return LibraryQueryService(ResourceRepository(session), TaskSummaryRepository(session))

    async def _make(self, repo, title: str, type_: ResourceType = ResourceType.IMAGE):
        return await repo.create(
            Resource(type=type_, title=title, status=ResourceStatus.ACTIVE)
        )

    async def _file(self, repo, resource_id: int, index: int, **values):
        values.setdefault("role", "primary")
        return await repo.add_file(
            resource_id,
            path=str(self.root / f"{resource_id}-{index}.bin"),
            sha256=None,
            size=values.pop("size", None),
            format_=values.pop("format_", "jpg"),
            duration=values.pop("duration", None),
            width=values.pop("width", None),
            height=values.pop("height", None),
            bitrate=values.pop("bitrate", None),
            exif_taken_at=values.pop("exif_taken_at", None),
            **values,
        )

    @staticmethod
    def _expected_order(ids, values, order: str):
        non_null = [rid for rid in ids if values[rid] is not None]
        nulls = [rid for rid in ids if values[rid] is None]
        reverse = order == "desc"
        non_null.sort(key=lambda rid: rid, reverse=reverse)
        non_null.sort(key=lambda rid: values[rid], reverse=reverse)
        nulls.sort(key=lambda rid: rid, reverse=reverse)
        return non_null + nulls

    async def _assert_sort(self, svc, session, type_, sort_field, ids, values) -> None:
        for order in ("asc", "desc"):
            with self.subTest(sort=sort_field.value, order=order, phase="full"):
                full = await svc.list_page(
                    type_, ResourceStatus.ACTIVE, 100, 0, sort_field, order, include_total=True
                )
                expected = self._expected_order(ids, values, order)
                self.assertEqual([item.id for item in full.items], expected)
                self.assertEqual(full.total, len(expected))

            with self.subTest(sort=sort_field.value, order=order, phase="keyset"):
                seen: list[int] = []
                after_key: str | None = None
                after_id: int | None = None
                for _ in range(50):
                    page = await svc.list_page(
                        type_, ResourceStatus.ACTIVE, 2, 0, sort_field, order,
                        after_key=after_key, after_id=after_id, include_total=False,
                    )
                    seen.extend(item.id for item in page.items)
                    if not page.has_more:
                        break
                    self.assertIsNotNone(page.next_key)
                    self.assertIsNotNone(page.next_id)
                    after_key, after_id = page.next_key, page.next_id
                self.assertEqual(seen, expected)

    async def test_image_file_max_sum_and_pixel_sorts(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            svc = self._svc(session)
            specs = {
                "img-a": [
                    dict(width=200, height=100, size=5, exif_taken_at="2024-01-01 00:00:00"),
                    dict(width=400, height=50, size=7, exif_taken_at="2023-01-01 00:00:00"),
                ],
                "img-b": [dict(width=400, height=200, size=0, exif_taken_at="2023-01-01 00:00:00")],
                "img-c": [],
                "img-d": [dict(width=None, height=300, size=None, exif_taken_at=None)],
                "img-e": [dict(width=1920, height=1080, size=None, exif_taken_at="2022-01-01 00:00:00")],
                "img-f": [dict(width=400, height=50, size=0, exif_taken_at="2023-01-01 00:00:00")],
            }
            ids: dict[str, int] = {}
            for title, files in specs.items():
                row = await self._make(repo, title)
                ids[title] = row.id
                for index, file_values in enumerate(files):
                    await self._file(repo, row.id, index, **file_values)

            def agg(title: str, pick, combine):
                values = [pick(f) for f in specs[title]]
                values = [v for v in values if v is not None]
                return combine(values) if values else None

            all_ids = list(ids.values())
            values_by_sort = {
                ResourceSortField.SIZE: {
                    ids[t]: agg(t, lambda f: f.get("size"), sum) if any(
                        f.get("size") is not None for f in specs[t]
                    ) else None for t in specs
                },
                ResourceSortField.WIDTH: {
                    ids[t]: agg(t, lambda f: f.get("width"), max) for t in specs
                },
                ResourceSortField.HEIGHT: {
                    ids[t]: agg(t, lambda f: f.get("height"), max) for t in specs
                },
                ResourceSortField.TAKEN_AT: {
                    ids[t]: agg(t, lambda f: f.get("exif_taken_at"), max) for t in specs
                },
                ResourceSortField.PIXEL_AREA: {
                    ids[t]: agg(t, lambda f: f.get("width") * f.get("height")
                                if f.get("width") is not None and f.get("height") is not None else None,
                                max) for t in specs
                },
            }
            for sort_field, values in values_by_sort.items():
                await self._assert_sort(svc, session, ResourceType.IMAGE, sort_field, all_ids, values)

    async def test_video_duration_bitrate_resolution_sorts(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            svc = self._svc(session)
            specs = {
                "vid-a": [
                    dict(duration=100.5, bitrate=1000, width=1920, height=1080),
                    dict(duration=50, bitrate=3000, width=1280, height=720, role="page"),
                ],
                "vid-b": [dict(duration=100.5, bitrate=None, width=1920, height=1080)],
                "vid-c": [],
                "vid-d": [dict(duration=None, bitrate=None, width=None, height=None)],
                "vid-e": [dict(duration=0, bitrate=0, width=640, height=480)],
            }
            ids: dict[str, int] = {}
            for title, files in specs.items():
                row = await self._make(repo, title, ResourceType.VIDEO)
                ids[title] = row.id
                for index, file_values in enumerate(files):
                    await self._file(repo, row.id, index, **file_values)

            all_ids = list(ids.values())

            def agg(title: str, pick):
                values = [pick(f) for f in specs[title] if pick(f) is not None]
                return max(values) if values else None

            values_by_sort = {
                ResourceSortField.DURATION: {ids[t]: agg(t, lambda f: f.get("duration")) for t in specs},
                ResourceSortField.BITRATE: {ids[t]: agg(t, lambda f: f.get("bitrate")) for t in specs},
                ResourceSortField.RESOLUTION: {
                    ids[t]: agg(t, lambda f: f.get("width") * f.get("height")
                                if f.get("width") is not None and f.get("height") is not None else None)
                    for t in specs
                },
            }
            for sort_field, values in values_by_sort.items():
                await self._assert_sort(svc, session, ResourceType.VIDEO, sort_field, all_ids, values)

    async def test_comic_page_count_keeps_zero_for_missing_files(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            svc = self._svc(session)
            specs = {
                "comic-a": [],
                "comic-b": [dict()],
                "comic-c": [dict(), dict(role="page"), dict(role="page"), dict(role="page")],
                "comic-d": [dict(role="page")],
                "comic-e": [dict(role="page"), dict(role="page")],
                "comic-f": [dict(role="page"), dict(role="page")],
                "comic-g": [dict(), dict(role="other")],
            }
            ids: dict[str, int] = {}
            for title, files in specs.items():
                row = await self._make(repo, title, ResourceType.COMIC)
                ids[title] = row.id
                for index, file_values in enumerate(files):
                    await self._file(repo, row.id, index, **file_values)

            values = {
                ids[t]: sum(1 for f in files if f.get("role") == "page") for t, files in specs.items()
            }
            self.assertEqual(values[ids["comic-a"]], 0)
            await self._assert_sort(
                svc, session, ResourceType.COMIC, ResourceSortField.PAGE_COUNT, list(ids.values()), values
            )

    async def test_anime_episode_count_preaggregates_seasons_and_keeps_zero(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            svc = self._svc(session)
            specs = {
                "anime-a": [],
                "anime-b": [[]],
                "anime-c": [[1, 2]],
                "anime-d": [[1], [2, 3, 4]],
                "anime-e": [[1, 2]],
                "anime-f": [[1]],
            }
            ids: dict[str, int] = {}
            for title, seasons in specs.items():
                row = await self._make(repo, title, ResourceType.ANIME)
                ids[title] = row.id
                file_row = await self._file(repo, row.id, 0)
                for season_index, episodes in enumerate(seasons, start=1):
                    season = SeasonRow(resource_id=row.id, season_number=season_index)
                    session.add(season)
                    await session.flush()
                    for episode_number in episodes:
                        session.add(EpisodeRow(
                            season_id=season.id,
                            file_id=file_row.id,
                            episode_number=episode_number,
                        ))
            await session.commit()
            values = {ids[t]: sum(len(e) for e in seasons) for t, seasons in specs.items()}
            self.assertEqual(values[ids["anime-a"]], 0)
            self.assertEqual(values[ids["anime-b"]], 0)
            await self._assert_sort(
                svc, session, ResourceType.ANIME, ResourceSortField.EPISODE_COUNT,
                list(ids.values()), values,
            )


if __name__ == "__main__":
    unittest.main()
