"""空库示例种子：用户主动触发、空库写入、幂等、不覆盖已有内容。"""

from __future__ import annotations

import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.library.api.seed import seed_demo
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.library.infrastructure.seed import (
    DEMO_IMAGE_COUNT,
    DEMO_VIDEO_COUNT,
    seed_demo_if_empty,
)
from app.shared.db.migrations import migrate

DEMO_TOTAL = DEMO_IMAGE_COUNT + DEMO_VIDEO_COUNT


class SeedDemoServiceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        db = self.root / "t.db"
        conn = sqlite3.connect(db)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{db.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def test_empty_library_seed_succeeds_and_is_idempotent(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            first = await seed_demo((repo, None))  # type: ignore[arg-type]
            second = await seed_demo((repo, None))  # type: ignore[arg-type]
            self.assertEqual(first.created, DEMO_TOTAL)
            self.assertEqual(first.total, DEMO_TOTAL)
            self.assertEqual(second.created, 0)
            self.assertEqual(second.total, DEMO_TOTAL)
            self.assertEqual(await repo.count_all(), DEMO_TOTAL)
            self.assertEqual(await repo.count(type_=ResourceType.IMAGE), DEMO_IMAGE_COUNT)
            self.assertEqual(await repo.count(type_=ResourceType.VIDEO), DEMO_VIDEO_COUNT)
            rows = await repo.list(limit=500)
            self.assertEqual(len(rows), DEMO_TOTAL)
            # 示例封面全部是库内本地 SVG data URI，不依赖 picsum 等远程图床。
            self.assertTrue(all((row.cover_path or "").startswith("data:image/svg+xml") for row in rows))
            self.assertTrue(all(not row.private for row in rows))

    async def test_non_empty_library_is_not_overwritten(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            mine = await repo.create(
                Resource(type=ResourceType.AV, title="我的资源", status=ResourceStatus.ACTIVE)
            )
            result = await seed_demo((repo, None))  # type: ignore[arg-type]
            self.assertEqual(result.created, 0)
            self.assertEqual(result.total, 1)
            self.assertEqual(await repo.count_all(), 1)
            kept = await repo.get(int(mine.id))
            self.assertIsNotNone(kept)
            self.assertEqual(kept.title, "我的资源")  # type: ignore[union-attr]

    async def test_hidden_private_only_library_still_blocks_seed(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            mine = await repo.create(
                Resource(type=ResourceType.IMAGE, title="隐私图片", status=ResourceStatus.ACTIVE)
            )
            await repo.set_private([int(mine.id)], True)
            # 锁定态下普通 count 看不到隐私资源；种子判空不能用它。
            self.assertEqual(await repo.count(), 0)
            self.assertEqual(await repo.count_all(), 1)
            result = await seed_demo((repo, None))  # type: ignore[arg-type]
            self.assertEqual(result.created, 0)
            self.assertEqual(result.total, 1)
            self.assertEqual(await repo.count_all(), 1)

    async def test_trashed_only_library_still_blocks_seed(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            await repo.create(
                Resource(type=ResourceType.VIDEO, title="回收站视频", status=ResourceStatus.TRASHED)
            )
            result = await seed_demo((repo, None))  # type: ignore[arg-type]
            self.assertEqual(result.created, 0)
            self.assertEqual(result.total, 1)

    async def test_concurrent_seed_writes_only_once(self) -> None:
        async def run_one() -> int:
            async with self.factory() as session:
                return await seed_demo_if_empty(ResourceRepository(session))

        results = await asyncio.gather(run_one(), run_one(), run_one())
        self.assertEqual(sorted(results), [0, 0, DEMO_TOTAL])
        async with self.factory() as session:
            self.assertEqual(await ResourceRepository(session).count_all(), DEMO_TOTAL)


class SeedDemoHttpTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self._tmp.name).resolve()
        self.db = self.root / "seed_http.db"
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(
            f"sqlite+aiosqlite:///{self.db.as_posix()}", poolclass=NullPool
        )
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

        from app.main import app
        from app.shared.config import settings
        from app.shared.db.db import get_session

        async def _session_override():
            async with self.factory() as session:
                yield session

        self._prev_token = settings.token
        settings.token = ""
        self.app = app
        self.get_session = get_session
        app.dependency_overrides[get_session] = _session_override
        # 不进入 lifespan：只验证路由与处理函数，不会自动 seed 或碰真实数据目录。
        self.client = TestClient(app)

    def tearDown(self) -> None:
        import asyncio

        from app.shared.config import settings

        self.client.close()
        asyncio.run(self.engine.dispose())
        self.app.dependency_overrides.pop(self.get_session, None)
        settings.token = self._prev_token
        self._tmp.cleanup()

    def test_post_seed_demo_route_is_registered_and_idempotent(self) -> None:
        first = self.client.post("/library/seed/demo")
        self.assertEqual(first.status_code, 200, first.text)
        body = first.json()["data"]
        self.assertEqual(body["created"], DEMO_TOTAL)
        self.assertEqual(body["total"], DEMO_TOTAL)
        second = self.client.post("/library/seed/demo")
        self.assertEqual(second.status_code, 200, second.text)
        self.assertEqual(second.json()["data"]["created"], 0)
        self.assertEqual(second.json()["data"]["total"], DEMO_TOTAL)

    def test_seed_demo_route_does_not_touch_existing_content(self) -> None:
        conn = sqlite3.connect(self.db)
        try:
            with conn:
                conn.execute(
                    "INSERT INTO resources (type, title, status) VALUES ('image', '用户自己的图片', 'active')"
                )
        finally:
            conn.close()
        resp = self.client.post("/library/seed/demo")
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(resp.json()["data"], {"created": 0, "total": 1})
        conn = sqlite3.connect(self.db)
        try:
            rows = conn.execute("SELECT title FROM resources").fetchall()
        finally:
            conn.close()
        self.assertEqual(rows, [("用户自己的图片",)])
