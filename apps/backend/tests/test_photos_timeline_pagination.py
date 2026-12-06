"""时间线 keyset 分页：无重复/无遗漏、顺序稳定、has_more/next_cursor 契约。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.application.photos import InvalidTimelineCursor, PhotoTimelineService
from app.library.application.import_service import ImportService
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.import_job_store import ImportJobState
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate
from app.shared.fs.file_ops import FileOps


class PhotoTimelinePaginationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.db_path = self.root / "t.db"
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")

        @event.listens_for(self.engine.sync_engine, "connect")
        def _on_connect(dbapi_conn, _record) -> None:
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.store = self.root / "library"
        self.ops = FileOps()

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    def _png(self, name: str, seed: int = 0) -> Path:
        path = self.root / (name.rsplit(".", 1)[0] + ".jpg")
        path.parent.mkdir(parents=True, exist_ok=True)
        color = ((seed * 60) % 256, (seed * 90) % 256, (seed * 30) % 256)
        Image.new("RGB", (4, 4), color).save(path, format="JPEG")
        return path

    async def _import_image(self, session, path: Path) -> int:
        repo = ResourceRepository(session)
        job = ImportJobState(id=f"j-{path.name}")
        await ImportService(repo, store_root=self.store, file_ops=self.ops).run(
            job, ResourceType.IMAGE, "file", [str(path)]
        )
        self.assertEqual(job.imported, 1)
        items = await repo.list(ResourceType.IMAGE, None, 10, 0, "desc")
        assert items[0].id is not None
        return items[0].id

    def _photos(self, session) -> PhotoTimelineService:
        return PhotoTimelineService(ResourceRepository(session))

    @staticmethod
    def _flatten(page) -> list[int]:
        ids = [photo.id for day in page.days for photo in day.photos]
        ids.extend(photo.id for photo in page.unknown_photos)
        return ids

    async def _collect_pages(
        self,
        photos: PhotoTimelineService,
        *,
        limit: int,
        **kwargs,
    ) -> tuple[list, list[int]]:
        pages = []
        seen: list[int] = []
        cursor: str | None = None
        while True:
            page = await photos.timeline(limit=limit, cursor=cursor, **kwargs)
            pages.append(page)
            seen.extend(self._flatten(page))
            if not page.has_more:
                break
            self.assertIsNotNone(page.next_cursor)
            cursor = page.next_cursor
            self.assertLess(len(pages), 50, "分页未收敛")
        return pages, seen

    async def _seed_dated_and_untimed(self, session) -> list[int]:
        """12 张图：3 张无拍摄时间、9 张按日期分组（含同时间并列）。"""
        repo = ResourceRepository(session)
        specs = [
            ("2026-10-18T09:00:00", 3),
            ("2026-10-17T09:00:00", 4),
            ("2026-10-16T09:00:00", 2),
        ]
        ids: list[int] = []
        seed = 0
        for taken_at, count in specs:
            for _ in range(count):
                seed += 1
                rid = await self._import_image(session, self._png(f"p{seed}.png", seed))
                file_row = await repo.get_file_by_role(rid, "primary")
                assert file_row is not None
                await repo.update_file_exif(file_row.id, taken_at=taken_at, lat=None, lng=None)
                ids.append(rid)
        for _ in range(3):
            seed += 1
            ids.append(await self._import_image(session, self._png(f"p{seed}.png", seed)))
        await repo.commit()
        return ids

    async def test_pagination_matches_legacy_order_without_dup_or_gap(self) -> None:
        async with self.factory() as session:
            ids = await self._seed_dated_and_untimed(session)
            photos = self._photos(session)
            kwargs = dict(include_all=True, type_=ResourceType.IMAGE, year=None, month=None,
                          category_ids=None, tag_ids=None, include_untimed=True)

            legacy = await photos.timeline(**kwargs)
            self.assertEqual(legacy.total, len(ids))
            self.assertFalse(legacy.has_more)
            self.assertIsNone(legacy.next_cursor)
            legacy_ids = self._flatten(legacy)

            pages, seen = await self._collect_pages(photos, limit=5, **kwargs)
            self.assertEqual(len(pages), 3)
            self.assertEqual([page.has_more for page in pages], [True, True, False])
            self.assertIsNone(pages[-1].next_cursor)
            self.assertEqual(len(seen), len(set(seen)), "分页出现重复资源")
            self.assertEqual(set(seen), set(ids), "分页遗漏资源")
            self.assertEqual(seen, legacy_ids, "分页顺序与全量顺序不一致")
            self.assertTrue(all(page.total == len(ids) for page in pages))
            self.assertEqual(sum(page.unknown_count for page in pages), 3)

    async def test_pagination_orders_same_taken_at_by_id_desc(self) -> None:
        async with self.factory() as session:
            ids = await self._seed_dated_and_untimed(session)
            repo = ResourceRepository(session)
            tied: list[int] = []
            for rid in ids:
                file_row = await repo.get_file_by_role(rid, "primary")
                if file_row is not None and file_row.exif_taken_at == "2026-10-18T09:00:00":
                    tied.append(rid)
            self.assertEqual(len(tied), 3)
            photos = self._photos(session)
            pages, _seen = await self._collect_pages(
                photos,
                limit=3,
                include_all=False,
                type_=ResourceType.IMAGE,
                year=None,
                month=None,
                category_ids=None,
                tag_ids=None,
            )
            self.assertEqual(self._flatten(pages[0]), sorted(tied, reverse=True))

    async def test_pagination_across_media_scope_interleaves_types(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            image_ids: list[int] = []
            for seed, taken_at in enumerate(
                ["2026-10-17T10:00:00", "2026-10-16T10:00:00", "2026-10-15T10:00:00"], start=1
            ):
                rid = await self._import_image(session, self._png(f"m{seed}.png", seed))
                file_row = await repo.get_file_by_role(rid, "primary")
                await repo.update_file_exif(file_row.id, taken_at=taken_at, lat=None, lng=None)
                image_ids.append(rid)
            video = await repo.create(
                Resource(type=ResourceType.VIDEO, title="clip", status=ResourceStatus.ACTIVE)
            )
            assert video.id is not None
            await repo.add_file(
                video.id,
                path=str(self.root / "clip.mp4"),
                sha256="v" * 64,
                size=1024,
                format_="mp4",
                role="primary",
                width=1920,
                height=1080,
                duration=12.5,
                exif_taken_at="2026-10-17T12:00:00",
            )
            await repo.commit()
            photos = self._photos(session)
            kwargs = dict(include_all=False, scope="media", year=None, month=None,
                          category_ids=None, tag_ids=None)
            legacy = await photos.timeline(**kwargs)
            pages, seen = await self._collect_pages(photos, limit=2, **kwargs)
            self.assertEqual(seen, self._flatten(legacy))
            self.assertEqual({photo.kind for page in pages for day in page.days for photo in day.photos},
                             {"image", "video"})
            self.assertGreaterEqual(len(pages), 2)

    async def test_cursor_requires_valid_payload(self) -> None:
        async with self.factory() as session:
            await self._seed_dated_and_untimed(session)
            photos = self._photos(session)
            with self.assertRaises(InvalidTimelineCursor):
                await photos.timeline(
                    include_all=False,
                    type_=ResourceType.IMAGE,
                    year=None,
                    month=None,
                    category_ids=None,
                    tag_ids=None,
                    limit=5,
                    cursor="not-a-valid-cursor!!",
                )

    async def test_year_filter_applies_to_paginated_dated_tiles(self) -> None:
        async with self.factory() as session:
            await self._seed_dated_and_untimed(session)
            photos = self._photos(session)
            kwargs = dict(
                include_all=False,
                type_=ResourceType.IMAGE,
                year=2026,
                month=10,
                category_ids=None,
                tag_ids=None,
            )
            legacy = await photos.timeline(**kwargs)
            self.assertEqual(legacy.total, 9)
            pages, seen = await self._collect_pages(photos, limit=4, **kwargs)
            self.assertEqual(seen, self._flatten(legacy))
            self.assertTrue(all(page.total == 9 for page in pages))


if __name__ == "__main__":
    unittest.main()
