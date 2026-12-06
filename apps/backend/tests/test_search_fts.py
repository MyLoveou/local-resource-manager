"""资源搜索 FTS5：trigram 子串命中、触发器同步、短查询 LIKE 回退。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import delete, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.application.schemas import ResourcePatch, ResourceSortField
from app.library.application.use_cases import LibraryQueryService
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.orm import ResourceRow
from app.library.infrastructure.repositories import ResourceRepository, TaskSummaryRepository
from app.shared.db.migrations import MIGRATIONS_DIR, migrate


def _fts_phrase(phrase: str) -> str:
    return '"' + phrase.replace('"', '""') + '"'


class ResourceSearchFtsTests(unittest.IsolatedAsyncioTestCase):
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

    async def _create(self, session, title: str, **kwargs) -> Resource:
        repo = ResourceRepository(session)
        return await repo.create(
            Resource(type=ResourceType.IMAGE, title=title, status=ResourceStatus.ACTIVE, **kwargs)
        )

    async def _search(self, session, q: str) -> list[str]:
        page = await self._svc(session).list_page(
            ResourceType.IMAGE,
            ResourceStatus.ACTIVE,
            80,
            0,
            ResourceSortField.CREATED_AT,
            "desc",
            q=q,
        )
        return sorted(item.title for item in page.items)

    async def _fts_rowids(self, session, phrase: str) -> list[int]:
        rows = (
            await session.execute(
                text("SELECT rowid FROM resource_fts WHERE resource_fts MATCH :q"),
                {"q": _fts_phrase(phrase)},
            )
        ).all()
        return sorted(int(row[0]) for row in rows)

    async def test_chinese_three_char_substring_hits(self) -> None:
        async with self.factory() as session:
            await self._create(session, "中华人民共和国万岁")
            await self._create(session, "无关资源标题")
            self.assertEqual(await self._search(session, "人民共"), ["中华人民共和国万岁"])
            self.assertEqual(await self._search(session, "人民共和"), ["中华人民共和国万岁"])
            self.assertEqual(await self._search(session, "共和国"), ["中华人民共和国万岁"])

    async def test_chinese_two_char_query_still_hits_via_like(self) -> None:
        async with self.factory() as session:
            await self._create(session, "海边日落")
            self.assertEqual(await self._search(session, "海边"), ["海边日落"])
            self.assertEqual(await self._search(session, "日落"), ["海边日落"])

    async def test_ascii_case_insensitive(self) -> None:
        async with self.factory() as session:
            await self._create(session, "Sunset Beach 2024")
            await self._create(session, "Mountain Trail")
            self.assertEqual(await self._search(session, "beach"), ["Sunset Beach 2024"])
            self.assertEqual(await self._search(session, "BEACH"), ["Sunset Beach 2024"])
            self.assertEqual(await self._search(session, "sUnSeT"), ["Sunset Beach 2024"])

    async def test_author_description_synopsis_hit(self) -> None:
        async with self.factory() as session:
            await self._create(session, "作品一", author="宫崎骏")
            await self._create(session, "作品二", description="吉卜力工作室出品")
            await self._create(session, "作品三", synopsis="千与千寻的神隐故事")
            await self._create(session, "作品四", author="新海诚")
            self.assertEqual(await self._search(session, "宫崎骏"), ["作品一"])
            self.assertEqual(await self._search(session, "吉卜力"), ["作品二"])
            self.assertEqual(await self._search(session, "千与千寻"), ["作品三"])

    async def test_short_query_down_to_one_char(self) -> None:
        async with self.factory() as session:
            await self._create(session, "海边日落")
            await self._create(session, "山")
            self.assertEqual(await self._search(session, "海"), ["海边日落"])
            self.assertEqual(await self._search(session, "山"), ["山"])

    async def test_special_characters_are_literal(self) -> None:
        async with self.factory() as session:
            await self._create(session, "100% pure 羊毛")
            await self._create(session, "1000 pure 羊毛")
            await self._create(session, "under_score name")
            await self._create(session, "axb name")
            await self._create(session, "double__underscore")
            await self._create(session, '她说"你好"')
            await self._create(session, "x a_b y")
            # FTS 路径（>=3 字）：% _ 引号按字面匹配，且引号按 FTS 短语转义
            self.assertEqual(await self._search(session, "100%"), ["100% pure 羊毛"])
            self.assertEqual(await self._search(session, "under_score"), ["under_score name"])
            self.assertEqual(await self._search(session, "a_b"), ["x a_b y"])
            self.assertEqual(await self._search(session, '说"你'), ['她说"你好"'])
            # 短查询 LIKE 路径：% 与 _ 已转义，不是通配符
            self.assertEqual(await self._search(session, "%"), ["100% pure 羊毛"])
            self.assertEqual(await self._search(session, "__"), ["double__underscore"])

    async def test_title_update_reindexes_old_and_new_terms(self) -> None:
        async with self.factory() as session:
            created = await self._create(session, "旧苹果园里")
            assert created.id is not None
            self.assertEqual(await self._search(session, "苹果园"), ["旧苹果园里"])
            await self._svc(session).patch(created.id, ResourcePatch(title="新香蕉林里"))
            self.assertEqual(await self._search(session, "苹果园"), [])
            self.assertEqual(await self._search(session, "香蕉林"), ["新香蕉林里"])
            # 索引直接查询也应同步（旧词 rowid 已移除、新词存在）
            self.assertEqual(await self._fts_rowids(session, "苹果园"), [])
            self.assertEqual(await self._fts_rowids(session, "香蕉林"), [created.id])

    async def test_delete_removes_from_index(self) -> None:
        async with self.factory() as session:
            created = await self._create(session, "要删除的草莓蛋糕")
            assert created.id is not None
            self.assertEqual(await self._search(session, "草莓蛋"), ["要删除的草莓蛋糕"])
            await session.execute(delete(ResourceRow).where(ResourceRow.id == created.id))
            await session.commit()
            self.assertEqual(await self._search(session, "草莓蛋"), [])
            self.assertEqual(await self._fts_rowids(session, "草莓蛋"), [])

    async def test_trashed_resource_not_in_active_search(self) -> None:
        async with self.factory() as session:
            created = await self._create(session, "回收站里的葡萄")
            assert created.id is not None
            await ResourceRepository(session).trash(created.id)
            # 软删除不删 FTS 行，但 ACTIVE 列表被 status 过滤，与 LIKE 行为一致
            self.assertEqual(await self._search(session, "里的葡"), [])
            self.assertEqual(await self._search(session, "葡萄"), [])

    async def test_tag_category_and_file_path_still_like_hit(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            tagged = await self._create(session, "普通资源甲")
            assert tagged.id is not None
            await self._svc(session).patch(tagged.id, ResourcePatch(tag_names=["夜景摄影"]))

            filed = await self._create(session, "普通资源乙")
            assert filed.id is not None
            await repo.add_file(
                filed.id,
                path=str(self.root / "vacation_photo.jpg"),
                sha256=None,
                size=10,
                format_="jpg",
                role="primary",
            )

            categorized = await self._create(session, "普通资源丙")
            assert categorized.id is not None
            cat = await repo.ensure_category("旅行记录")
            assert cat.id is not None
            # 分类搜索命中走 resource_categories 关联表，用 set_categories 建立关联
            await repo.set_categories(categorized.id, [cat.id])

            self.assertEqual(await self._search(session, "夜景摄"), ["普通资源甲"])
            self.assertEqual(await self._search(session, "vacat"), ["普通资源乙"])
            self.assertEqual(await self._search(session, "旅行记"), ["普通资源丙"])


class ResourceSearchFtsMigrationTests(unittest.TestCase):
    def test_migration_is_idempotent_and_syncs_raw_sql_writes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "t.db"
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            try:
                self.assertGreater(migrate(conn), 0)
                self.assertEqual(migrate(conn), 0)

                names = {
                    row["name"]
                    for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type IN ('table','trigger')"
                    )
                }
                self.assertIn("resource_fts", names)
                for trigger in ("resources_fts_ai", "resources_fts_au", "resources_fts_ad"):
                    self.assertIn(trigger, names)

                def match(phrase: str) -> list[int]:
                    return sorted(
                        int(row[0])
                        for row in conn.execute(
                            "SELECT rowid FROM resource_fts WHERE resource_fts MATCH ?",
                            (_fts_phrase(phrase),),
                        )
                    )

                conn.execute(
                    "INSERT INTO resources(id, title, author, description, synopsis, type, status, extra, storage_kind) "
                    "VALUES (1, '中华人民共和国万岁', '鲁迅', '关于人民的故事', '简介', 'image', 'active', '{}', 'owned')"
                )
                conn.commit()
                # 普通 INSERT（不经过 FTS 语句）由触发器同步进索引
                self.assertEqual(match("人民共"), [1])
                # trigram 只索引 3 字窗口：2 字词不产生索引项（查询层走 LIKE 回退）
                self.assertEqual(match("鲁迅"), [])

                # 0050 脚本重复执行：DROP/CREATE 触发器 + rebuild，不报错且结果一致
                sql = (MIGRATIONS_DIR / "0050_resource_search_fts.sql").read_text(encoding="utf-8")
                conn.executescript(sql)
                conn.executescript(sql)
                self.assertEqual(match("人民共"), [1])
                conn.execute("INSERT INTO resource_fts(resource_fts) VALUES('integrity-check')")
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
