"""连拍堆叠分组接口：相邻 ≤2 秒归组、散图丢弃、limit/日期/隐私过滤。

接口逻辑全部在 ``app/library/api/photo_bursts.py`` 内，仓储层只做数据准备；
测试直接调用路由函数（FastAPI 装饰器返回原函数），不依赖 router.py 挂载。
"""

from __future__ import annotations

import asyncio
import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.library.api.photo_bursts import (
    DEFAULT_GROUP_LIMIT,
    MAX_GROUP_LIMIT,
    _parse_taken_at,
    photo_bursts,
    router,
)
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.privacy_gate import lock, unlock
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.db import get_session
from app.shared.db.migrations import migrate


class PhotoBurstsContractTests(unittest.TestCase):
    """不碰数据库的契约测试：router 路径、Query 约束、时间解析。"""

    def test_router_contract_prefix_and_path(self) -> None:
        """router 前缀与路径固定，挂到 library 聚合路由后即 /library/photos/bursts。"""
        self.assertEqual(router.prefix, "/photos")
        routes = {route.path: route for route in router.routes}
        self.assertIn("/photos/bursts", routes)
        self.assertIn("GET", routes["/photos/bursts"].methods)

    def test_query_constraints_documented(self) -> None:
        """limit 默认 50、范围 1..200；camelCase 别名作为隐藏兼容参数存在。"""
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)
        schema = app.openapi()
        operation = schema["paths"]["/photos/bursts"]["get"]
        params = {param["name"]: param for param in operation["parameters"]}
        self.assertEqual(params["limit"]["schema"]["default"], DEFAULT_GROUP_LIMIT)
        self.assertEqual(params["limit"]["schema"]["minimum"], 1)
        self.assertEqual(params["limit"]["schema"]["maximum"], MAX_GROUP_LIMIT)
        self.assertEqual(params["limit"]["in"], "query")
        self.assertEqual(params["date_from"]["in"], "query")
        self.assertEqual(params["date_to"]["in"], "query")
        self.assertNotIn("dateFrom", params)  # 隐藏别名不进 OpenAPI
        self.assertNotIn("dateTo", params)

    def test_parse_taken_at_variants(self) -> None:
        """ISO、EXIF 原始冒号日期、Z 后缀都能解析；坏值返回 None 而不是抛异常。"""
        self.assertIsNone(_parse_taken_at(""))
        self.assertIsNone(_parse_taken_at("not-a-date"))
        self.assertEqual(_parse_taken_at("2026-10-17T10:00:00"), datetime(2026, 10, 17, 10, 0, 0))
        self.assertEqual(_parse_taken_at("2026-10-17 10:00:00"), datetime(2026, 10, 17, 10, 0, 0))
        self.assertEqual(_parse_taken_at("2026:10:17 10:00:00"), datetime(2026, 10, 17, 10, 0, 0))
        self.assertEqual(_parse_taken_at("2026-10-17T10:00:00Z"), datetime(2026, 10, 17, 10, 0, 0))


class PhotoBurstsApiTests(unittest.IsolatedAsyncioTestCase):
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
        # 隐私门默认可能因 app 导入被解锁，这里强制锁定，隐私过滤才可复现。
        lock()

    async def asyncTearDown(self) -> None:
        lock()
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _make_image(
        self,
        session,
        title: str,
        taken_at: str | None,
        *,
        width: int = 4000,
        height: int = 3000,
        thumbnail: bool = True,
        private: bool = False,
        resource_type: ResourceType = ResourceType.IMAGE,
        status: ResourceStatus = ResourceStatus.ACTIVE,
    ) -> dict[str, int | None]:
        repo = ResourceRepository(session)
        resource = await repo.create(
            Resource(type=resource_type, title=title, status=status)
        )
        assert resource.id is not None
        primary = await repo.add_file(
            resource.id,
            path=str(self.root / f"{title}.jpg"),
            sha256=None,
            size=10,
            format_="jpg",
            role="primary",
            width=width,
            height=height,
            exif_taken_at=taken_at,
        )
        thumb_id: int | None = None
        if thumbnail:
            thumb = await repo.add_file(
                resource.id,
                path=str(self.root / f"{title}.thumb.webp"),
                sha256=None,
                size=2,
                format_="webp",
                role="thumbnail",
                width=160,
                height=120,
            )
            thumb_id = thumb.id
        if private:
            await repo.set_private([resource.id], True)
        return {"id": resource.id, "primary": primary.id, "thumb": thumb_id}

    async def _list_bursts(
        self,
        session,
        *,
        date_from: str | None = None,
        date_to: str | None = None,
        limit: int | None = None,
        date_from_camel: str | None = None,
        date_to_camel: str | None = None,
    ) -> list:
        result = await photo_bursts(
            date_from=date_from,
            date_to=date_to,
            limit=DEFAULT_GROUP_LIMIT if limit is None else limit,
            date_from_camel=date_from_camel,
            date_to_camel=date_to_camel,
            session=session,
        )
        return result.groups

    async def test_adjacent_seconds_group_and_lonely_photo_dropped(self) -> None:
        """3 张相邻秒成 1 组、另一组 2 张、隔很久的散图不返回；字段与 URL 契约。"""
        async with self.factory() as session:
            a = await self._make_image(session, "a", "2026-10-17T10:00:00")
            b = await self._make_image(session, "b", "2026-10-17T10:00:01")
            # c 与 b 正好差 2 秒（闭区间）应同组；且故意没有缩略图，验证回退主文件流。
            c = await self._make_image(session, "c", "2026-10-17T10:00:03", thumbnail=False)
            d = await self._make_image(session, "d", "2026-10-17T09:00:00")
            e = await self._make_image(session, "e", "2026-10-17T09:00:02")
            lonely = await self._make_image(session, "lonely", "2026-10-17T08:00:00")

            groups = await self._list_bursts(session)

        self.assertEqual(len(groups), 2)
        first, second = groups
        self.assertEqual(first.count, 3)
        self.assertEqual(first.burst_id, f"burst-{a['id']}")
        self.assertEqual(first.taken_at, "2026-10-17T10:00:00")
        self.assertEqual([item.id for item in first.items], [a["id"], b["id"], c["id"]])
        self.assertEqual(
            [item.taken_at for item in first.items],
            ["2026-10-17T10:00:00", "2026-10-17T10:00:01", "2026-10-17T10:00:03"],
        )
        self.assertEqual((first.items[0].width, first.items[0].height), (4000, 3000))

        # 缩略图 URL：有 thumbnail 走 thumbnail 文件；没有则回退主文件。
        first_url = first.items[0].thumb_url.split("?")[0]
        self.assertEqual(first_url, f"/library/resources/{a['id']}/files/{a['thumb']}/content")
        fallback_url = first.items[2].thumb_url.split("?")[0]
        self.assertEqual(fallback_url, f"/library/resources/{c['id']}/files/{c['primary']}/content")
        self.assertEqual(first.items[0].title, "a")

        self.assertEqual(second.count, 2)
        self.assertEqual(second.taken_at, "2026-10-17T09:00:00")
        self.assertEqual([item.id for item in second.items], [d["id"], e["id"]])
        returned_ids = {item.id for group in groups for item in group.items}
        self.assertNotIn(lonely["id"], returned_ids)

        # 序列化必须是前端契约的 camelCase。
        async with self.factory() as session:
            dumped = (
                await photo_bursts(
                    date_from=None,
                    date_to=None,
                    limit=DEFAULT_GROUP_LIMIT,
                    date_from_camel=None,
                    date_to_camel=None,
                    session=session,
                )
            ).model_dump(by_alias=True)
        self.assertEqual(set(dumped), {"groups"})
        self.assertEqual(set(dumped["groups"][0]), {"burstId", "takenAt", "count", "items"})
        self.assertEqual(
            set(dumped["groups"][0]["items"][0]),
            {"id", "title", "thumbUrl", "width", "height", "takenAt"},
        )

    async def test_limit_returns_newest_groups_and_rejects_out_of_range(self) -> None:
        """limit 只截断组数、从新到旧；越界（0/201）在 helper 层报 ValueError。"""
        stamps = [
            "2026-10-17T08:00:00",
            "2026-10-17T09:00:00",
            "2026-10-17T10:00:00",
            "2026-10-17T11:00:00",
        ]
        async with self.factory() as session:
            for index, stamp in enumerate(stamps):
                await self._make_image(session, f"pair{index}a", stamp)
                await self._make_image(session, f"pair{index}b", stamp[:-2] + "01")

            all_groups = await self._list_bursts(session)
            limited = await self._list_bursts(session, limit=2)
            single = await self._list_bursts(session, limit=1)

            with self.assertRaises(ValueError):
                await self._list_bursts(session, limit=0)
            with self.assertRaises(ValueError):
                await self._list_bursts(session, limit=MAX_GROUP_LIMIT + 1)

        self.assertEqual(len(all_groups), 4)
        self.assertEqual(
            [group.taken_at for group in all_groups],
            [
                "2026-10-17T11:00:00",
                "2026-10-17T10:00:00",
                "2026-10-17T09:00:00",
                "2026-10-17T08:00:00",
            ],
        )
        self.assertEqual(
            [group.taken_at for group in limited],
            ["2026-10-17T11:00:00", "2026-10-17T10:00:00"],
        )
        self.assertEqual([group.taken_at for group in single], ["2026-10-17T11:00:00"])

    async def test_private_images_filtered_while_locked(self) -> None:
        """锁定态排除 private 图片：中间一张被滤掉后剩余 2 张仍成组，单张私有的组消失。"""
        async with self.factory() as session:
            await self._make_image(session, "x", "2026-10-17T10:00:00")
            await self._make_image(session, "secret-middle", "2026-10-17T10:00:01", private=True)
            await self._make_image(session, "z", "2026-10-17T10:00:02")
            await self._make_image(session, "p1", "2026-10-17T09:00:00", private=True)
            await self._make_image(session, "p2", "2026-10-17T09:00:01")

            locked = await self._list_bursts(session)

            unlock()  # 隐私门解锁后 private 不再参与过滤（与其它照片接口一致）
            unlocked = await self._list_bursts(session)
            lock()

        self.assertEqual(len(locked), 1)
        self.assertEqual(locked[0].count, 2)
        self.assertEqual([item.title for item in locked[0].items], ["x", "z"])
        # 隐私门解锁：两处私密图都回来，private 的 09:00 组变成完整 2 张。
        self.assertEqual(len(unlocked), 2)
        titles = {item.title for group in unlocked for item in group.items}
        self.assertEqual(titles, {"x", "secret-middle", "z", "p1", "p2"})
        self.assertTrue(
            any(group.count == 2 and group.taken_at == "2026-10-17T09:00:00" for group in unlocked)
        )

    async def test_date_range_and_camel_case_alias(self) -> None:
        """date_from/date_to 含边界；camelCase 别名同样生效。"""
        async with self.factory() as session:
            await self._make_image(session, "old-a", "2026-10-15T10:00:00")
            await self._make_image(session, "old-b", "2026-10-15T10:00:01")
            await self._make_image(session, "new-a", "2026-10-16T10:00:00")
            await self._make_image(session, "new-b", "2026-10-16T10:00:01")

            from_new = await self._list_bursts(session, date_from="2026-10-16")
            to_old = await self._list_bursts(session, date_to="2026-10-15")
            both_old = await self._list_bursts(
                session, date_from="2026-10-15", date_to="2026-10-15"
            )
            camel = await self._list_bursts(session, date_from_camel="2026-10-16")

        self.assertEqual([group.taken_at for group in from_new], ["2026-10-16T10:00:00"])
        self.assertEqual([group.taken_at for group in to_old], ["2026-10-15T10:00:00"])
        self.assertEqual([group.taken_at for group in both_old], ["2026-10-15T10:00:00"])
        self.assertEqual([group.taken_at for group in camel], ["2026-10-16T10:00:00"])

    async def test_non_image_and_inactive_are_ignored(self) -> None:
        """只取 type=image 且 active 的主文件；视频/回收站资源即使带拍摄时间也不参与。"""
        async with self.factory() as session:
            await self._make_image(session, "photo-a", "2026-10-17T10:00:00")
            await self._make_image(session, "photo-b", "2026-10-17T10:00:01")
            await self._make_image(
                session, "video-a", "2026-10-17T10:00:00", resource_type=ResourceType.VIDEO
            )
            await self._make_image(
                session, "video-b", "2026-10-17T10:00:01", resource_type=ResourceType.VIDEO
            )
            await self._make_image(
                session, "trashed-a", "2026-10-17T10:00:00", status=ResourceStatus.TRASHED
            )
            await self._make_image(
                session, "trashed-b", "2026-10-17T10:00:01", status=ResourceStatus.TRASHED
            )

            groups = await self._list_bursts(session)

        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0].count, 2)
        self.assertEqual([item.title for item in groups[0].items], ["photo-a", "photo-b"])

    async def test_keyset_pagination_across_chunks(self) -> None:
        """分页游标跨块拼组：缩小块大小后，同一组仍完整、同秒图片不丢不重。"""
        async with self.factory() as session:
            a = await self._make_image(session, "a", "2026-10-17T10:00:00")
            b = await self._make_image(session, "b", "2026-10-17T10:00:00")
            c = await self._make_image(session, "c", "2026-10-17T10:00:01")
            d = await self._make_image(session, "d", "2026-10-17T10:00:02")
            e = await self._make_image(session, "e", "2026-10-17T10:00:03")
            await self._make_image(session, "lonely", "2026-10-16T10:00:00")
            with patch("app.library.api.photo_bursts._FETCH_CHUNK_ROWS", 2):
                groups = await self._list_bursts(session)

        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0].count, 5)
        self.assertEqual(
            [item.id for item in groups[0].items],
            [a["id"], b["id"], c["id"], d["id"], e["id"]],
        )


class PhotoBurstsHttpTests(unittest.TestCase):
    """最小 FastAPI app 上验证真实 HTTP 契约：路径、camelCase 响应、limit 校验、别名。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        db_path = self.root / "http.db"
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        # NullPool：TestClient 在自己的事件循环里建/关连接，避免跨循环复用连接池。
        self.engine = create_async_engine(
            f"sqlite+aiosqlite:///{db_path.as_posix()}", poolclass=NullPool
        )

        @event.listens_for(self.engine.sync_engine, "connect")
        def _on_connect(dbapi_conn, _record) -> None:
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        asyncio.run(self._seed())
        app = FastAPI()
        app.include_router(router, prefix="/library")

        async def _session_override():
            async with self.factory() as session:
                yield session

        app.dependency_overrides[get_session] = _session_override
        self.client = TestClient(app)

    def tearDown(self) -> None:
        # 先关 TestClient 的 portal（结束其事件循环），再 dispose 引擎，
        # 避免 aiosqlite 连接线程在循环关闭后才被回收（R4）。
        self.client.close()
        asyncio.run(self.engine.dispose())
        self._tmp.cleanup()

    async def _seed(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            for title, taken_at in [
                ("new-a", "2026-10-17T10:00:00"),
                ("new-b", "2026-10-17T10:00:01"),
                ("old-a", "2026-10-15T10:00:00"),
                ("old-b", "2026-10-15T10:00:01"),
            ]:
                resource = await repo.create(
                    Resource(
                        type=ResourceType.IMAGE,
                        title=title,
                        status=ResourceStatus.ACTIVE,
                    )
                )
                assert resource.id is not None
                await repo.add_file(
                    resource.id,
                    path=str(self.root / f"{title}.jpg"),
                    sha256=None,
                    size=1,
                    format_="jpg",
                    role="primary",
                    exif_taken_at=taken_at,
                )

    def test_http_contract_and_query_validation(self) -> None:
        response = self.client.get("/library/photos/bursts")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(set(body), {"groups"})
        self.assertEqual(
            [group["takenAt"] for group in body["groups"]],
            ["2026-10-17T10:00:00", "2026-10-15T10:00:00"],
        )
        first = body["groups"][0]
        self.assertEqual(set(first), {"burstId", "takenAt", "count", "items"})
        self.assertTrue(first["burstId"].startswith("burst-"))
        self.assertEqual(
            set(first["items"][0]), {"id", "title", "thumbUrl", "width", "height", "takenAt"}
        )
        self.assertTrue(first["items"][0]["thumbUrl"].startswith("/library/resources/"))

        limited = self.client.get("/library/photos/bursts", params={"limit": 1})
        self.assertEqual(
            [group["takenAt"] for group in limited.json()["groups"]], ["2026-10-17T10:00:00"]
        )

        self.assertEqual(
            self.client.get("/library/photos/bursts", params={"limit": 0}).status_code, 422
        )
        self.assertEqual(
            self.client.get("/library/photos/bursts", params={"limit": 201}).status_code, 422
        )

        # snake_case 为主契约，camelCase 为隐藏兼容别名，两者都生效。
        snake_dated = self.client.get(
            "/library/photos/bursts", params={"date_from": "2026-10-17"}
        )
        self.assertEqual(
            [group["takenAt"] for group in snake_dated.json()["groups"]],
            ["2026-10-17T10:00:00"],
        )
        camel_dated = self.client.get(
            "/library/photos/bursts", params={"dateFrom": "2026-10-16"}
        )
        self.assertEqual(
            [group["takenAt"] for group in camel_dated.json()["groups"]],
            ["2026-10-17T10:00:00"],
        )


if __name__ == "__main__":
    unittest.main()
