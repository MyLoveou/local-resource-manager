"""批量操作跨类型 / 剧集级恢复的回归锁。

- 工作目录（及任意类型）的批量分类 / 标签 / 回收站走通用契约；分类必须传该资源
  自己的 type，错误类型会逐条返回 ``category type mismatch``。
- 回收站是资源级的：软删番剧只改 ``resources.status``，季 / 集 / 特典原样保留，
  恢复后 ``seasons`` / ``episodes`` / ``extras`` 都随详情返回（需求 US-S.6）。
"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.application.schemas import ResourceSortField
from app.library.application.use_cases import LibraryQueryService
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import CategoryRepository, ResourceRepository, TaskSummaryRepository
from app.shared.db.migrations import migrate
from app.shared.fs.file_ops import FileOps


class BatchCrossTypeTests(unittest.IsolatedAsyncioTestCase):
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

    def _svc(self, session) -> LibraryQueryService:
        return LibraryQueryService(
            ResourceRepository(session),
            TaskSummaryRepository(session),
            file_ops=self.ops,
            store_root=self.store,
        )

    async def _resource(self, session, type_: ResourceType, title: str) -> int:
        created = await ResourceRepository(session).create(
            Resource(type=type_, title=title, status=ResourceStatus.ACTIVE)
        )
        assert created.id is not None
        return created.id

    async def test_work_directory_supports_batch_categories_tags_and_trash(self) -> None:
        async with self.factory() as session:
            rid = await self._resource(session, ResourceType.WORK_DIRECTORY, "项目 A")
            category = await CategoryRepository(session).create(
                ResourceType.WORK_DIRECTORY, None, "进行中"
            )
            assert category.id is not None
            svc = self._svc(session)

            added = await svc.batch("add_categories", [rid], category_ids=[category.id])
            self.assertEqual(added.ok, [rid])
            self.assertEqual(added.failed, [])
            got = await ResourceRepository(session).get(rid)
            assert got is not None
            self.assertEqual([row.id for row in got.categories], [category.id])

            tagged = await svc.batch("add_tags", [rid], tag_names=["重要"])
            self.assertEqual(tagged.ok, [rid])
            got = await ResourceRepository(session).get(rid)
            assert got is not None
            self.assertEqual([row.name for row in got.tags], ["重要"])

            trashed = await svc.batch("trash", [rid])
            self.assertEqual(trashed.ok, [rid])
            restored = await svc.batch("restore", [rid])
            self.assertEqual(restored.ok, [rid])
            got = await ResourceRepository(session).get(rid)
            assert got is not None
            self.assertEqual(got.status, ResourceStatus.ACTIVE)
            self.assertEqual(len(got.tags), 1)

    async def test_category_of_other_type_fails_with_reason_not_silently(self) -> None:
        async with self.factory() as session:
            work_id = await self._resource(session, ResourceType.WORK_DIRECTORY, "项目 B")
            image_id = await self._resource(session, ResourceType.IMAGE, "图 B")
            image_category = await CategoryRepository(session).create(
                ResourceType.IMAGE, None, "精选"
            )
            assert image_category.id is not None

            result = await self._svc(session).batch(
                "add_categories", [work_id, image_id], category_ids=[image_category.id]
            )
            self.assertEqual(result.ok, [image_id])
            self.assertEqual([(row.id, row.message) for row in result.failed], [(work_id, "category type mismatch")])

    async def test_series_restore_keeps_seasons_episodes_and_extras(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            rid = await self._resource(session, ResourceType.ANIME, "作品 C")
            video = self.root / "ep01.mkv"
            video.parent.mkdir(parents=True, exist_ok=True)
            video.write_bytes(b"video")
            file_row = await repo.add_file(
                rid,
                path=str(video),
                sha256=None,
                size=video.stat().st_size,
                format_="mkv",
                role="episode",
            )
            season = await repo.add_season(rid, 1)
            assert season.id is not None
            episode = await repo.add_episode(
                season.id, file_row.id, 1, title="第一集"
            )
            extra_file = await repo.add_file(
                rid,
                path=str(self.root / "extra01.mkv"),
                sha256=None,
                size=1,
                format_="mkv",
                role="extra",
            )
            extra = await repo.add_extra(rid, extra_file.id, title="特典一")
            episode_id = episode.id
            extra_id = extra.id
            svc = self._svc(session)

            trashed = await svc.trash(rid)
            assert trashed is not None
            self.assertEqual(trashed.status, ResourceStatus.TRASHED)
            page = await svc.list_page(
                None, ResourceStatus.TRASHED, 80, 0, ResourceSortField.CREATED_AT, "desc"
            )
            self.assertIn(rid, {item.id for item in page.items})

            # 回收站中的作品详情仍完整：只软删了资源行。
            in_trash = await repo.get(rid)
            assert in_trash is not None
            self.assertEqual([s.id for s in in_trash.seasons], [season.id])
            self.assertEqual([e.id for e in in_trash.seasons[0].episodes], [episode_id])
            self.assertEqual([e.id for e in in_trash.extras], [extra_id])

            restored = await svc.restore(rid)
            assert restored is not None
            self.assertEqual(restored.status, ResourceStatus.ACTIVE)
            self.assertIsNone(restored.deleted_at)
            self.assertEqual([(s.id, s.season_number) for s in restored.seasons], [(season.id, 1)])
            self.assertEqual(
                [(e.id, e.episode_number, e.title) for e in restored.seasons[0].episodes],
                [(episode_id, 1, "第一集")],
            )
            self.assertEqual([(e.id, e.title) for e in restored.extras], [(extra_id, "特典一")])

            # 批量回收站/恢复也保留子树（US-S.6 的批量入口）。
            self.assertEqual((await svc.batch("trash", [rid])).ok, [rid])
            self.assertEqual((await svc.batch("restore", [rid])).ok, [rid])
            again = await repo.get(rid)
            assert again is not None
            self.assertEqual(again.status, ResourceStatus.ACTIVE)
            self.assertEqual([e.id for e in again.seasons[0].episodes], [episode_id])
            self.assertEqual([e.id for e in again.extras], [extra_id])


if __name__ == "__main__":
    unittest.main()
