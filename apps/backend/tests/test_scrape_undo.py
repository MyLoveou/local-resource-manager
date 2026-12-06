"""刮削可撤销：只恢复仍未被手改的标题/简介，并按作品或季隔离。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.scrape.application.text_undo import remember, snapshot, undo
from app.shared.db.migrations import migrate


class ScrapeTextUndoTests(unittest.IsolatedAsyncioTestCase):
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

    async def _resource(self, type_: ResourceType, title: str = "原标题", synopsis: str = "原简介") -> int:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=type_, title=title, synopsis=synopsis, status=ResourceStatus.ACTIVE)
            )
            await repo.add_file(
                resource.id,
                path=str(self.root / "f.bin"),
                sha256="0" * 64,
                size=1,
                format_="bin",
                role="primary",
            )
            await session.commit()
            assert resource.id is not None
            return resource.id

    async def test_undo_restores_title_and_synopsis(self) -> None:
        rid = await self._resource(ResourceType.VIDEO)
        async with self.factory() as session:
            before = await snapshot(session, rid, None)
            await session.execute(text("UPDATE resources SET title='刮削标题', synopsis='刮削简介' WHERE id=:id"), {"id": rid})
            await remember(session, rid, None, before)
            await session.commit()
        async with self.factory() as session:
            result = await undo(session, rid, None)
        self.assertEqual(sorted(result["restored"]), ["synopsis", "title"])
        async with self.factory() as session:
            row = (await session.execute(text("SELECT title, synopsis FROM resources WHERE id=:id"), {"id": rid})).first()
        self.assertEqual(tuple(row), ("原标题", "原简介"))

    async def test_manual_edit_after_scrape_is_kept(self) -> None:
        rid = await self._resource(ResourceType.VIDEO)
        async with self.factory() as session:
            before = await snapshot(session, rid, None)
            await session.execute(text("UPDATE resources SET title='刮削标题', synopsis='刮削简介' WHERE id=:id"), {"id": rid})
            await remember(session, rid, None, before)
            await session.execute(text("UPDATE resources SET title='用户手改' WHERE id=:id"), {"id": rid})
            await session.commit()
        async with self.factory() as session:
            result = await undo(session, rid, None)
        self.assertEqual(result["restored"], ["synopsis"])
        async with self.factory() as session:
            row = (await session.execute(text("SELECT title, synopsis FROM resources WHERE id=:id"), {"id": rid})).first()
        self.assertEqual(tuple(row), ("用户手改", "原简介"))

    async def test_season_undo_does_not_touch_resource(self) -> None:
        rid = await self._resource(ResourceType.ANIME)
        async with self.factory() as session:
            repo = ResourceRepository(session)
            await repo.add_season(rid, 2, sort_index=2)
            await session.execute(text("UPDATE seasons SET title='季标题', synopsis='季简介' WHERE resource_id=:id AND season_number=2"), {"id": rid})
            await session.commit()
            before = await snapshot(session, rid, 2)
            await session.execute(text("UPDATE seasons SET title='新季标题', synopsis='新季简介' WHERE resource_id=:id AND season_number=2"), {"id": rid})
            await remember(session, rid, 2, before)
            await session.commit()
        async with self.factory() as session:
            result = await undo(session, rid, 2)
        self.assertEqual(sorted(result["restored"]), ["synopsis", "title"])
        async with self.factory() as session:
            resource = (await session.execute(text("SELECT title, synopsis FROM resources WHERE id=:id"), {"id": rid})).first()
            season = (await session.execute(text("SELECT title, synopsis FROM seasons WHERE resource_id=:id AND season_number=2"), {"id": rid})).first()
        self.assertEqual(tuple(season), ("季标题", "季简介"))
        self.assertEqual(tuple(resource), ("原标题", "原简介"))

    async def test_undo_without_snapshot_returns_empty(self) -> None:
        rid = await self._resource(ResourceType.VIDEO)
        async with self.factory() as session:
            result = await undo(session, rid, None)
        self.assertEqual(result["restored"], [])
        self.assertEqual(result["skipped"], [])


class ScrapeUndoScopeTests(unittest.IsolatedAsyncioTestCase):
    """标签、封面、季字段的撤销范围与手改跳过。"""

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

    async def _resource(self, type_: ResourceType, title: str = "原标题") -> int:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=type_, title=title, synopsis="原简介", status=ResourceStatus.ACTIVE)
            )
            await repo.add_file(
                resource.id,
                path=str(self.root / f"primary-{resource.id}.bin"),
                sha256=None,
                size=1,
                format_="bin",
                role="primary",
            )
            await session.commit()
            assert resource.id is not None
            return resource.id

    async def _file(self, rid: int, name: str, role: str = "cover") -> int:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            row = await repo.add_file(
                rid, path=str(self.root / name), sha256=None, size=1, format_="jpg", role=role
            )
            await session.commit()
            assert row.id is not None
            return row.id

    async def _scalars(self, sql: str, params: dict | None = None) -> list:
        async with self.factory() as session:
            rows = (await session.execute(text(sql), params or {})).scalars().all()
        return list(rows)

    async def _row(self, sql: str, params: dict | None = None):
        async with self.factory() as session:
            return (await session.execute(text(sql), params or {})).first()

    async def _files(self, rid: int) -> list[tuple[int, str, str]]:
        async with self.factory() as session:
            rows = (
                await session.execute(
                    text("SELECT id, role, path FROM files WHERE resource_id=:rid ORDER BY id"),
                    {"rid": rid},
                )
            ).all()
        return [(int(r[0]), str(r[1]), str(r[2])) for r in rows]

    async def test_undo_restores_tags_without_deleting_tag_entities(self) -> None:
        rid = await self._resource(ResourceType.VIDEO)
        other = await self._resource(ResourceType.VIDEO, title="另一部")
        async with self.factory() as session:
            repo = ResourceRepository(session)
            await repo.replace_tags(rid, ["原标签甲", "原标签乙"])
            await repo.replace_tags(other, ["别人的标签"])
            await session.commit()
            before = await snapshot(session, rid, None)
            await repo.add_tags_union(rid, ["刮削标签"], commit=False)
            await session.commit()
            await remember(session, rid, None, before)
            await session.commit()
        async with self.factory() as session:
            result = await undo(session, rid, None)
        self.assertEqual(result["restored"], ["tags"])
        names = await self._scalars(
            "SELECT t.name FROM tags t JOIN resource_tags rt ON rt.tag_id=t.id "
            "WHERE rt.resource_id=:rid ORDER BY t.name",
            {"rid": rid},
        )
        self.assertEqual(sorted(names), sorted(["原标签甲", "原标签乙"]))
        other_names = await self._scalars(
            "SELECT t.name FROM tags t JOIN resource_tags rt ON rt.tag_id=t.id "
            "WHERE rt.resource_id=:rid ORDER BY t.name",
            {"rid": other},
        )
        self.assertEqual(other_names, ["别人的标签"])
        # 刮削新建的标签词条保留，只回滚关联（不误删标签实体）
        kept = await self._scalars("SELECT COUNT(*) FROM tags WHERE name IN ('刮削标签','原标签甲','原标签乙','别人的标签')")
        self.assertEqual(kept, [4])

    async def test_manual_tag_edit_is_kept(self) -> None:
        rid = await self._resource(ResourceType.VIDEO)
        async with self.factory() as session:
            repo = ResourceRepository(session)
            await repo.replace_tags(rid, ["原标签"])
            await session.commit()
            before = await snapshot(session, rid, None)
            await repo.add_tags_union(rid, ["刮削标签"], commit=False)
            await session.commit()
            await remember(session, rid, None, before)
            await repo.replace_tags(rid, ["手改标签"])
            await session.commit()
        async with self.factory() as session:
            result = await undo(session, rid, None)
        self.assertEqual(result["restored"], [])
        self.assertEqual(result["skipped"], ["tags"])
        names = await self._scalars(
            "SELECT t.name FROM tags t JOIN resource_tags rt ON rt.tag_id=t.id WHERE rt.resource_id=:rid",
            {"rid": rid},
        )
        self.assertEqual(names, ["手改标签"])

    async def test_undo_restores_previous_cover_reference(self) -> None:
        rid = await self._resource(ResourceType.VIDEO)
        old_id = await self._file(rid, "cover.jpg")
        old_path = str(self.root / "cover.jpg")
        async with self.factory() as session:
            await session.execute(
                text("UPDATE resources SET cover_path=:p, extra='{\"coverOrigin\":\"user\"}' WHERE id=:rid"),
                {"p": f"/library/resources/{rid}/files/{old_id}/content", "rid": rid},
            )
            await session.commit()
            before = await snapshot(session, rid, None)
            # 模拟刮削换封面：旧行改 cover_previous、旧文件挪到 cover-undo-*，新行是 cover
            new_id = await ResourceRepository(session).add_file(
                rid, path=str(self.root / "cover-new.jpg"), sha256=None, size=1,
                format_="jpg", role="cover", commit=False,
            )
            await session.execute(
                text("UPDATE files SET role='cover_previous', path=:p WHERE id=:id"),
                {"p": str(self.root / f"cover-undo-{old_id}.jpg"), "id": old_id},
            )
            await session.execute(
                text("UPDATE resources SET cover_path=:p, extra='{\"coverOrigin\":\"scraped\"}' WHERE id=:rid"),
                {"p": f"/library/resources/{rid}/files/{new_id.id}/content", "rid": rid},
            )
            await session.commit()
            await remember(session, rid, None, before)
            await session.commit()
        async with self.factory() as session:
            result = await undo(session, rid, None)
        self.assertEqual(result["restored"], ["cover_file_id"])
        files = await self._files(rid)
        # 旧文件和新文件都还在，只交换引用
        self.assertEqual(len(files), 3)
        roles = {fid: role for fid, role, _ in files}
        self.assertEqual(roles[old_id], "cover")
        self.assertEqual(roles[new_id.id], "cover_previous")
        row = await self._row(
            "SELECT cover_path, json_extract(extra,'$.coverOrigin') FROM resources WHERE id=:rid",
            {"rid": rid},
        )
        self.assertEqual(row[0], f"/library/resources/{rid}/files/{old_id}/content")
        self.assertEqual(row[1], "user")

    async def test_manual_cover_replacement_is_kept(self) -> None:
        rid = await self._resource(ResourceType.VIDEO)
        old_id = await self._file(rid, "cover.jpg")
        async with self.factory() as session:
            await session.execute(
                text("UPDATE resources SET cover_path=:p WHERE id=:rid"),
                {"p": f"/library/resources/{rid}/files/{old_id}/content", "rid": rid},
            )
            await session.commit()
            before = await snapshot(session, rid, None)
            new_id = await ResourceRepository(session).add_file(
                rid, path=str(self.root / "cover-new.jpg"), sha256=None, size=1,
                format_="jpg", role="cover", commit=False,
            )
            await session.execute(
                text("UPDATE resources SET cover_path=:p WHERE id=:rid"),
                {"p": f"/library/resources/{rid}/files/{new_id.id}/content", "rid": rid},
            )
            await session.commit()
            await remember(session, rid, None, before)
            # 用户之后自己换封面
            user_id = await ResourceRepository(session).add_file(
                rid, path=str(self.root / "cover-user.jpg"), sha256=None, size=1,
                format_="jpg", role="cover", commit=False,
            )
            await session.execute(
                text("UPDATE files SET role='cover_previous' WHERE id=:id"), {"id": new_id.id}
            )
            await session.execute(
                text("UPDATE resources SET cover_path=:p, extra='{\"coverOrigin\":\"user\"}' WHERE id=:rid"),
                {"p": f"/library/resources/{rid}/files/{user_id.id}/content", "rid": rid},
            )
            await session.commit()
        async with self.factory() as session:
            result = await undo(session, rid, None)
        self.assertEqual(result["restored"], [])
        self.assertEqual(result["skipped"], ["cover_file_id"])
        row = await self._row("SELECT cover_path FROM resources WHERE id=:rid", {"rid": rid})
        self.assertEqual(row[0], f"/library/resources/{rid}/files/{user_id.id}/content")

    async def test_undo_restores_season_fields_and_cover(self) -> None:
        rid = await self._resource(ResourceType.ANIME)
        cover_a = await self._file(rid, "season02-cover.jpg", role="season_cover")
        cover_b = await self._file(rid, "season02-cover-b.jpg", role="season_cover")
        async with self.factory() as session:
            repo = ResourceRepository(session)
            await repo.add_season(rid, 2, sort_index=2)
            await session.execute(
                text(
                    "UPDATE seasons SET title='旧季标题', synopsis='旧季简介', "
                    "catalog_json='{\"original_title\":\"旧\"}', cover_file_id=:cover "
                    "WHERE resource_id=:rid AND season_number=2"
                ),
                {"cover": cover_a, "rid": rid},
            )
            await session.commit()
            before = await snapshot(session, rid, 2)
            await session.execute(
                text(
                    "UPDATE seasons SET title='新季标题', synopsis='新季简介', "
                    "catalog_json='{\"original_title\":\"新\"}', cover_file_id=:cover, "
                    "scraped_source='fake:2' WHERE resource_id=:rid AND season_number=2"
                ),
                {"cover": cover_b, "rid": rid},
            )
            await session.commit()
            await remember(session, rid, 2, before)
            await session.commit()
        async with self.factory() as session:
            result = await undo(session, rid, 2)
        self.assertEqual(sorted(result["restored"]), ["catalog", "cover_file_id", "synopsis", "title"])
        self.assertEqual(result["skipped"], [])
        season = await self._row(
            "SELECT title, synopsis, catalog_json, cover_file_id FROM seasons "
            "WHERE resource_id=:rid AND season_number=2",
            {"rid": rid},
        )
        self.assertEqual(tuple(season), ("旧季标题", "旧季简介", '{"original_title":"旧"}', cover_a))
        # 季撤销只改引用：两张封面文件行都保留，作品标题也不动
        files = await self._files(rid)
        season_rows = {fid for fid, role, _ in files if role == "season_cover"}
        self.assertEqual(season_rows, {cover_a, cover_b})
        resource = await self._row("SELECT title FROM resources WHERE id=:rid", {"rid": rid})
        self.assertEqual(resource[0], "原标题")

    async def test_manual_season_field_edit_is_kept(self) -> None:
        rid = await self._resource(ResourceType.ANIME)
        async with self.factory() as session:
            repo = ResourceRepository(session)
            await repo.add_season(rid, 2, sort_index=2)
            await session.commit()
            before = await snapshot(session, rid, 2)
            await session.execute(
                text(
                    "UPDATE seasons SET title='刮削季标题', synopsis='刮削季简介', "
                    "catalog_json='{\"original_title\":\"新\"}' "
                    "WHERE resource_id=:rid AND season_number=2"
                ),
                {"rid": rid},
            )
            await session.commit()
            await remember(session, rid, 2, before)
            await session.execute(
                text("UPDATE seasons SET title='手改季标题' WHERE resource_id=:rid AND season_number=2"),
                {"rid": rid},
            )
            await session.commit()
        async with self.factory() as session:
            result = await undo(session, rid, 2)
        self.assertEqual(sorted(result["restored"]), ["catalog", "synopsis"])
        self.assertEqual(result["skipped"], ["title"])
        season = await self._row(
            "SELECT title, synopsis, catalog_json FROM seasons "
            "WHERE resource_id=:rid AND season_number=2",
            {"rid": rid},
        )
        self.assertEqual(tuple(season), ("手改季标题", None, None))
