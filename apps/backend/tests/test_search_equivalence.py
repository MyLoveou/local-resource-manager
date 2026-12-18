"""搜索集合式改写（04 M1）与旧语义等价的回归测试。

参照实现（oracle）完全在 Python 侧按改造前的规则逐条判定：
- 文本：``len(q.strip()) >= 3`` 走 FTS5 trigram（直接查 resource_fts），否则走
  ``lower(col) LIKE '%q%'`` 的字面子串（``%``/``_``/引号不是通配符）；
- 分类/标签：``lower(name)`` 的字面子串；
- 文件：``lower(path)`` / ``lower(coalesce(format, ''))`` 的字面子串，
  纯数字且命中清晰度档位时再加宽/高相等；
- 四路取并集；锁定态排除 private 资源与 private 分类子树；只列 active。
"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.application.list_query import CLARITY_PX, normalize_q
from app.library.application.schemas import ResourceSortField
from app.library.application.use_cases import LibraryQueryService
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure import privacy_gate
from app.library.infrastructure.orm import (
    CategoryRow,
    FileRow,
    ResourceCategoryRow,
    ResourceRow,
    ResourceTagRow,
    TagRow,
)
from app.library.infrastructure.repositories import (
    ResourceRepository,
    TaskSummaryRepository,
)
from app.shared.db.migrations import migrate

FTS_MIN_Q = 3


def _phrase(q: str) -> str:
    return '"' + q.replace('"', '""') + '"'


class SearchEquivalenceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        privacy_gate.lock()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.db_path = self.root / "t.db"
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.session = self.factory()
        self.svc = LibraryQueryService(
            ResourceRepository(self.session), TaskSummaryRepository(self.session)
        )
        await self._seed()

    async def asyncTearDown(self) -> None:
        privacy_gate.lock()
        await self.session.close()
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _make(self, title: str, *, type_: ResourceType = ResourceType.IMAGE, **kwargs) -> Resource:
        repo = ResourceRepository(self.session)
        kwargs.setdefault("status", ResourceStatus.ACTIVE)
        return await repo.create(Resource(type=type_, title=title, **kwargs))

    async def _seed(self) -> None:
        repo = ResourceRepository(self.session)
        # 文本（标题/作者/描述/简介）+ 短词 LIKE 回退
        await self._make("海边日落")
        await self._make(
            "Sunset Beach 2024",
            author="宫崎骏",
            description="吉卜力工作室出品",
            synopsis="千与千寻的神隐故事",
        )
        await self._make("100% pure 羊毛")
        await self._make("1000 pure 羊毛")
        await self._make("under_score name")
        await self._make("double__underscore")
        await self._make('她说"你好"')
        await self._make("x a_b y")

        tagged = await self._make("普通资源甲")
        await repo.replace_tags(tagged.id, ["夜景摄影"])

        filed = await self._make("普通资源乙")
        await repo.add_file(
            filed.id,
            path=str(self.root / "vacation_photo.jpg"),
            sha256=None,
            size=10,
            format_="jpg",
            role="primary",
            width=1080,
            height=720,
        )
        other_format = await self._make("普通资源丁")
        await repo.add_file(
            other_format.id,
            path=str(self.root / "clip.bin"),
            sha256=None,
            size=10,
            format_="MKV",
            role="primary",
            width=640,
            height=360,
        )

        categorized = await self._make("普通资源丙")
        cat = await repo.ensure_category("旅行记录")
        await repo.set_categories(categorized.id, [cat.id])

        # 非清晰度档位的纯数字仍可按文本命中
        await self._make("编号1234", type_=ResourceType.VIDEO)

        # 锁定态必须隐藏：资源自身 private、private 分类的子孙分类
        await self._make("keyword 私密资源", private=True)
        secret_root = await repo.ensure_category("私密旅行")
        secret_child = await repo.ensure_category("私密子分类")
        await self.session.execute(
            update(CategoryRow).where(CategoryRow.id == secret_root.id).values(private=1)
        )
        await self.session.execute(
            update(CategoryRow).where(CategoryRow.id == secret_child.id).values(parent_id=secret_root.id)
        )
        await self.session.commit()
        hidden_by_category = await self._make("秘密旅行计划")
        await repo.set_categories(hidden_by_category.id, [secret_child.id])

        trashed = await self._make("keyword 回收站")
        await repo.trash(trashed.id)

    async def _oracle(
        self,
        q: str | None,
        *,
        type_: ResourceType | None = None,
        locked: bool = True,
    ) -> set[int]:
        """按改造前 ``or_(text_hit, cat_hit, tag_hit, file_hit)`` 的语义求命中集合。"""
        q = normalize_q(q)
        rows = (await self.session.execute(select(ResourceRow))).scalars().all()
        files = (await self.session.execute(select(FileRow))).scalars().all()
        tag_links = (
            await self.session.execute(
                select(ResourceTagRow.resource_id, TagRow.name).join(
                    TagRow, TagRow.id == ResourceTagRow.tag_id
                )
            )
        ).all()
        cat_links = (
            await self.session.execute(
                select(ResourceCategoryRow.resource_id, CategoryRow.id).join(
                    CategoryRow, CategoryRow.id == ResourceCategoryRow.category_id
                )
            )
        ).all()
        categories = {
            int(c.id): c for c in (await self.session.execute(select(CategoryRow))).scalars().all()
        }
        files_by_res: dict[int, list[FileRow]] = {}
        for f in files:
            files_by_res.setdefault(int(f.resource_id), []).append(f)
        tags_by_res: dict[int, list[str]] = {}
        for rid, name in tag_links:
            tags_by_res.setdefault(int(rid), []).append(str(name))
        cats_by_res: dict[int, list[int]] = {}
        for rid, cid in cat_links:
            cats_by_res.setdefault(int(rid), []).append(int(cid))

        def category_hidden(cat_id: int) -> bool:
            seen: set[int] = set()
            cur = categories.get(cat_id)
            while cur is not None and int(cur.id) not in seen:
                seen.add(int(cur.id))
                if cur.private:
                    return True
                cur = categories.get(int(cur.parent_id)) if cur.parent_id is not None else None
            return False

        qs = q or ""
        use_fts = len(qs.strip()) >= FTS_MIN_Q
        fts_ids: set[int] = set()
        if q and use_fts:
            fts_rows = await self.session.execute(
                text("SELECT rowid FROM resource_fts WHERE resource_fts MATCH :q"),
                {"q": _phrase(qs.strip())},
            )
            fts_ids = {int(r[0]) for r in fts_rows.all()}
        low = qs.lower()

        def like(value: str | None) -> bool:
            return qs != "" and low in (value or "").lower()

        def digit_dims() -> int | None:
            if qs.isdigit() and int(qs) in CLARITY_PX:
                return int(qs)
            return None

        dim = digit_dims()
        expected: set[int] = set()
        for row in rows:
            if row.status != ResourceStatus.ACTIVE.value:
                continue
            if type_ is not None and row.type != type_.value:
                continue
            rid = int(row.id)
            if locked and (
                row.private == 1 or any(category_hidden(cid) for cid in cats_by_res.get(rid, []))
            ):
                continue
            if qs:
                if use_fts:
                    text_hit = rid in fts_ids
                else:
                    text_hit = any(
                        like(v)
                        for v in (row.title, row.author, row.description, row.synopsis)
                    )
                cat_hit = any(like(categories[cid].name) for cid in cats_by_res.get(rid, []) if cid in categories)
                tag_hit = any(like(name) for name in tags_by_res.get(rid, []))
                file_hit = False
                for f in files_by_res.get(rid, []):
                    if like(f.path) or like(f.format):
                        file_hit = True
                        break
                    if dim is not None and (f.width == dim or f.height == dim):
                        file_hit = True
                        break
                if not (text_hit or cat_hit or tag_hit or file_hit):
                    continue
            expected.add(rid)
        return expected

    async def _page(self, q: str | None, *, type_: ResourceType | None = None, include_total: bool = True):
        return await self.svc.list_page(
            type_,
            ResourceStatus.ACTIVE,
            200,
            0,
            ResourceSortField.CREATED_AT,
            "desc",
            q=q,
            include_total=include_total,
        )

    async def test_every_query_branch_matches_legacy_semantics_locked(self) -> None:
        queries = [
            "海边", "海", "日落", "海边日",  # LIKE 回退 / FTS 中文
            "beach", "BEACH", "sUnSeT", "Sunset Beach",  # 大小写与短语
            "宫崎骏", "吉卜力", "千与千寻",  # 作者 / 描述 / 简介
            "100%", "%", "1000",  # 字面 %，不是通配符
            "under_score", "__", "a_b", '说"你',  # 字面 _ 与引号
            "1080", "720", "480", "1234",  # 清晰度档位 / 普通数字
            "vacat", "vacation_photo", "jpg", "MKV", "mkv",  # 文件名与格式
            "夜景", "夜景摄", "夜景摄影",  # 标签
            "旅行", "旅行记", "旅行记录",  # 分类
            "keyword", "秘密", "私密",  # 隐私 / 回收站不得泄漏
            "zzz-no-match", "", "   ",
        ]
        for q in queries:
            with self.subTest(q=q):
                page = await self._page(q)
                expected = await self._oracle(q)
                self.assertEqual({item.id for item in page.items}, expected)
                self.assertEqual(page.total, len(expected))

    async def test_unlocked_state_returns_private_hits_too(self) -> None:
        privacy_gate.unlock()
        try:
            for q in ("keyword", "秘密", "旅行", "私密"):
                with self.subTest(q=q):
                    page = await self._page(q)
                    expected = await self._oracle(q, locked=False)
                    self.assertEqual({item.id for item in page.items}, expected)
                    # 解锁态确实会放回被锁定的命中（"keyword"/"秘密"/"私密" 命中私有资源）
                    self.assertTrue(len(page.items) >= 1)
        finally:
            privacy_gate.lock()

    async def test_type_filter_and_search_count(self) -> None:
        page = await self._page("1234", type_=ResourceType.IMAGE)
        self.assertEqual(page.items, [])
        self.assertEqual(page.total, 0)
        page = await self._page("1234", type_=ResourceType.VIDEO)
        self.assertEqual([item.title for item in page.items], ["编号1234"])
        self.assertEqual(page.total, 1)

    async def test_search_results_paginate_with_keyset_in_same_order(self) -> None:
        q = "普通"
        full = await self._page(q, include_total=False)
        ordered = [item.id for item in full.items]
        self.assertGreater(len(ordered), 2)
        seen: list[int] = []
        after_key: str | None = None
        after_id: int | None = None
        for _ in range(20):
            page = await self.svc.list_page(
                None,
                ResourceStatus.ACTIVE,
                2,
                0,
                ResourceSortField.CREATED_AT,
                "desc",
                q=q,
                after_key=after_key,
                after_id=after_id,
                include_total=False,
            )
            seen.extend(item.id for item in page.items)
            if not page.has_more:
                break
            after_key, after_id = page.next_key, page.next_id
        self.assertEqual(seen, ordered)


if __name__ == "__main__":
    unittest.main()
