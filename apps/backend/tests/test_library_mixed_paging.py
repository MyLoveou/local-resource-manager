"""全库混排 keyset 翻页：加载更多不再重复首页。

回归对象：04 数据与性能 M3 —— 混排分支曾固定要求 ``after_key is None``，
返回不带 ``next_key/next_id``，前端 loadMore 又不传 offset，于是每次「加载更多」
都重新取首页。
"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.application.schemas import ResourceSortField
from app.library.application.use_cases import LibraryQueryService
from app.library.infrastructure import privacy_gate
from app.library.infrastructure.orm import (
    CategoryRow,
    CollectionItemRow,
    CollectionRow,
    ResourceCategoryRow,
    ResourceRow,
)
from app.library.infrastructure.repositories import ResourceRepository, TaskSummaryRepository
from app.shared.db.migrations import migrate


class MixedPagingTests(unittest.IsolatedAsyncioTestCase):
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

    async def _seed(self, session) -> None:
        """4 资源 + 3 合集，时间戳故意制造并列：

        - 02 秒同秒上有资源 2、3 与合集 2（rid 与 kind 都要参与定序）
        - 03 秒上有资源 1 与合集 1（同秒同 rid，只有 kind 能区分）
        """
        stamps = {
            "resource": [("r1", "2026-01-01 00:00:03"), ("r2", "2026-01-01 00:00:02"),
                         ("r3", "2026-01-01 00:00:02"), ("r4", "2026-01-01 00:00:01")],
            "collection": [("c1", "2026-01-01 00:00:03"), ("c2", "2026-01-01 00:00:02"),
                           ("c3", "2026-01-01 00:00:01")],
        }
        for title, ts in stamps["resource"]:
            session.add(ResourceRow(
                type="image", title=title, status="active", created_at=ts, updated_at=ts,
            ))
        for title, ts in stamps["collection"]:
            session.add(CollectionRow(title=title, created_at=ts, updated_at=ts))
        await session.commit()

    @staticmethod
    def _key(item) -> tuple[str, int]:
        """混排条目在两种 id 命名空间下的唯一键（资源 id 与合集 id 各自自增）。"""
        if getattr(item, "card_type", None) == "collection":
            return ("collection", int(item.id))
        return ("resource", int(item.id))

    async def test_load_more_walks_three_distinct_pages(self) -> None:
        async with self.factory() as session:
            await self._seed(session)
            svc = self._svc(session)
            seen: list[tuple[str, int]] = []
            pages: list[list[tuple[str, int]]] = []
            after_key: str | None = None
            after_id: int | None = None
            for _ in range(5):  # 上限保护，正常 3 页结束
                page = await svc.list_page(
                    None, None, 3, 0, ResourceSortField.CREATED_AT, "desc",
                    after_key=after_key, after_id=after_id,
                )
                keys = [self._key(item) for item in page.items]
                pages.append(keys)
                seen.extend(keys)
                if not page.has_more:
                    break
                self.assertIsNotNone(page.next_key, "混排页必须返回 next_key")
                self.assertIsNotNone(page.next_id, "混排页必须返回 next_id")
                after_key, after_id = page.next_key, page.next_id

            self.assertEqual(len(pages), 3, f"应恰好 3 页，实际 {len(pages)}")
            self.assertEqual(pages[0], [("resource", 1), ("collection", 1), ("resource", 3)])
            self.assertEqual(pages[1], [("resource", 2), ("collection", 2), ("resource", 4)])
            self.assertEqual(pages[2], [("collection", 3)])
            self.assertEqual(len(seen), len(set(seen)), f"跨页出现重复条目：{seen}")
            self.assertEqual(len(seen), 7)
            self.assertNotEqual(pages[0], pages[1], "第 2 页不能等于第 1 页")

    async def test_cursor_page_reports_zero_offset_and_no_total(self) -> None:
        async with self.factory() as session:
            await self._seed(session)
            svc = self._svc(session)
            first = await svc.list_page(
                None, None, 3, 0, ResourceSortField.CREATED_AT, "desc",
            )
            self.assertEqual(first.total, 7)
            second = await svc.list_page(
                None, None, 3, 0, ResourceSortField.CREATED_AT, "desc",
                after_key=first.next_key, after_id=first.next_id, include_total=False,
            )
            self.assertEqual(second.offset, 0, "游标页不应依赖 offset")
            self.assertIsNone(second.total)

    async def test_repeating_same_cursor_is_idempotent(self) -> None:
        async with self.factory() as session:
            await self._seed(session)
            svc = self._svc(session)
            first = await svc.list_page(None, None, 3, 0, ResourceSortField.CREATED_AT, "desc")
            again = await svc.list_page(
                None, None, 3, 0, ResourceSortField.CREATED_AT, "desc",
                after_key=first.next_key, after_id=first.next_id,
            )
            repeated = await svc.list_page(
                None, None, 3, 0, ResourceSortField.CREATED_AT, "desc",
                after_key=first.next_key, after_id=first.next_id,
            )
            self.assertEqual([self._key(i) for i in again.items],
                             [self._key(i) for i in repeated.items])

    async def test_foreign_cursor_falls_back_to_regular_path(self) -> None:
        """非混排形状的 after_key（普通 keyset 键）不能进混排分支。"""
        async with self.factory() as session:
            await self._seed(session)
            svc = self._svc(session)
            page = await svc.list_page(
                None, None, 3, 0, ResourceSortField.CREATED_AT, "desc",
                after_key="2026-01-01 00:00:02", after_id=2,
            )
            # 走普通 keyset 路径（只有资源、没有合集卡），且没有静默退回首页
            self.assertTrue(all(getattr(item, "card_type", None) != "collection" for item in page.items))
            self.assertNotIn(("resource", 1), [self._key(i) for i in page.items])

    async def test_next_cursor_uses_wire_camel_case(self) -> None:
        """信封字段名要和前端 api-schema 对齐（nextKey/nextId）。"""
        async with self.factory() as session:
            await self._seed(session)
            svc = self._svc(session)
            first = await svc.list_page(None, None, 3, 0, ResourceSortField.CREATED_AT, "desc")
            payload = first.model_dump(by_alias=True, mode="json")
            # 首页末条是资源 3（同秒里 rid 最大）
            self.assertEqual(payload["nextKey"], "2026-01-01 00:00:02|resource")
            self.assertEqual(payload["nextId"], 3)

    async def test_tie_heavy_keyset_and_offset_match_oracle_with_filters(self) -> None:
        """多值并列 + 隐私/回收站/已归集：分支下推后的 keyset 仍逐条等价全量排序。"""
        privacy_gate.lock()
        try:
            async with self.factory() as session:
                stamps = [f"2026-01-01 00:00:0{s}" for s in (1, 2, 3, 4)]
                for i in range(1, 31):
                    ts = stamps[(i - 1) % len(stamps)]
                    session.add(ResourceRow(
                        id=i, type="image", title=f"r{i}",
                        status="trashed" if i in (4, 17) else "active",
                        private=1 if i in (8, 21) else 0,
                        created_at=ts, updated_at=ts,
                    ))
                for c in range(1, 13):
                    ts = stamps[(c - 1) % len(stamps)]
                    session.add(CollectionRow(
                        id=c, title=f"c{c}", created_at=ts, updated_at=ts,
                    ))
                session.add_all([
                    CategoryRow(id=1, type="image", name="private-root", private=1),
                    CategoryRow(id=2, type="image", parent_id=1, name="private-child", private=0),
                    CategoryRow(id=3, type="image", name="public", private=0),
                ])
                # 3/14 同时在公开与隐私子树中（应隐藏）；9 只属于公开分类（应显示）。
                session.add_all([
                    ResourceCategoryRow(resource_id=3, category_id=2),
                    ResourceCategoryRow(resource_id=3, category_id=3),
                    ResourceCategoryRow(resource_id=14, category_id=2),
                    ResourceCategoryRow(resource_id=9, category_id=3),
                ])
                # 已归集资源（默认列表排除）；含一个隐私资源验证两个条件互不影响。
                collected = {1, 2, 3, 5, 9, 10, 22}
                session.add_all([
                    CollectionItemRow(collection_id=(i % 12) + 1, resource_id=rid, position=0)
                    for i, rid in enumerate(sorted(collected))
                ])
                await session.commit()

                svc = self._svc(session)
                hidden = {3, 8, 14, 21}
                inactive = {4, 17}
                resources = [
                    ("resource", i, stamps[(i - 1) % len(stamps)])
                    for i in range(1, 31)
                    if i not in inactive
                ]
                collections = [
                    ("collection", c, stamps[(c - 1) % len(stamps)]) for c in range(1, 13)
                ]

                def oracle(exclude_collected: bool, locked: bool):
                    rows = [
                        (kind, rid, ts) for kind, rid, ts in resources
                        if not locked or rid not in hidden
                    ]
                    if exclude_collected:
                        rows = [row for row in rows if row[1] not in collected]
                    return [
                        (kind, rid)
                        for kind, rid, _ts in sorted(
                            rows + collections, key=lambda row: (row[2], row[1], row[0]), reverse=True
                        )
                    ]

                async def walk(page_size: int, *, exclude_collected: bool):
                    seen: list[tuple[str, int]] = []
                    after_key: str | None = None
                    after_id: int | None = None
                    first_total = None
                    for page_no in range(80):
                        page = await svc.list_page(
                            None, None, page_size, 0, ResourceSortField.CREATED_AT, "desc",
                            after_key=after_key, after_id=after_id,
                            include_total=page_no == 0,
                            include_collected=not exclude_collected,
                        )
                        if page_no == 0:
                            first_total = page.total
                        seen.extend(self._key(item) for item in page.items)
                        if not page.has_more:
                            break
                        self.assertIsNotNone(page.next_key)
                        self.assertIsNotNone(page.next_id)
                        after_key, after_id = page.next_key, page.next_id
                    else:
                        self.fail("keyset 未在 80 页内结束")
                    return seen, first_total

                expected = oracle(True, True)
                for size in (1, 2, 7, 50):
                    seen, total = await walk(size, exclude_collected=True)
                    self.assertEqual(seen, expected, f"pageSize={size}")
                    self.assertEqual(total, len(expected), f"pageSize={size}")
                    self.assertEqual(len(seen), len(set(seen)))

                expected_all = oracle(False, True)
                seen, total = await walk(3, exclude_collected=False)
                self.assertEqual(seen, expected_all)
                self.assertEqual(total, len(expected_all))

                # offset 分支同样按每个 offset 返回全量排序的切片（保留 API 兼容）。
                for offset in range(0, len(expected), 4):
                    page = await svc.list_page(
                        None, None, 4, offset, ResourceSortField.CREATED_AT, "desc",
                        include_total=False,
                    )
                    self.assertEqual(
                        [self._key(item) for item in page.items],
                        expected[offset:offset + 4],
                        f"offset={offset}",
                    )
                    self.assertEqual(page.has_more, offset + 4 < len(expected))

                privacy_gate.unlock()
                expected_unlocked = oracle(True, False)
                seen, total = await walk(5, exclude_collected=True)
                self.assertEqual(seen, expected_unlocked)
                self.assertEqual(total, len(expected_unlocked))
                self.assertTrue(any(kind == "resource" and rid in hidden for kind, rid in seen))
        finally:
            privacy_gate.lock()
