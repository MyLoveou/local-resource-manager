"""照片地图视口过滤：primary 文件坐标落入 minLat/maxLat/minLng/maxLng（含边界）。

覆盖：室内/室外/边界/空坐标资源、与 mapVisible/mapOnly 组合、缺参不过滤、
不传参保持旧契约、分页路径同样应用视口过滤。
"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.photos import photo_timeline
from app.library.application.photos import PhotoTimelineService
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.main import app
from app.shared.db.migrations import migrate

# 上海附近的视口，四个参数齐全。
VIEWPORT = {"min_lat": 30.0, "max_lat": 32.0, "min_lng": 120.0, "max_lng": 122.0}


class PhotoMapViewportTests(unittest.IsolatedAsyncioTestCase):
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

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    def _photos(self, session) -> PhotoTimelineService:
        return PhotoTimelineService(ResourceRepository(session))

    async def _make(
        self,
        session,
        title: str,
        *,
        lat: float | None,
        lng: float | None,
        taken_at: str | None,
        map_visible: bool | None = None,
    ) -> int:
        repo = ResourceRepository(session)
        resource = await repo.create(
            Resource(
                type=ResourceType.IMAGE,
                title=title,
                status=ResourceStatus.ACTIVE,
                map_visible=map_visible,
            )
        )
        assert resource.id is not None
        await repo.add_file(
            resource.id,
            path=str(self.root / f"{title}.jpg"),
            sha256=None,
            size=10,
            format_="jpg",
            role="primary",
            exif_taken_at=taken_at,
            exif_lat=lat,
            exif_lng=lng,
        )
        return resource.id

    async def _seed(self, session) -> dict[str, int]:
        return {
            # 室内：视口中心
            "inside": await self._make(
                session, "inside", lat=31.0, lng=121.0, taken_at="2026-10-17T10:00:00"
            ),
            # 室外：北京，视口外
            "outside": await self._make(
                session, "outside", lat=39.9, lng=116.4, taken_at="2026-10-16T10:00:00"
            ),
            # 边界：视口西南角（含）
            "boundary_low": await self._make(
                session, "boundary-low", lat=30.0, lng=120.0, taken_at="2026-10-15T10:00:00"
            ),
            # 边界：视口东北角（含）
            "boundary_high": await self._make(
                session, "boundary-high", lat=32.0, lng=122.0, taken_at="2026-10-14T10:00:00"
            ),
            # 视口内但手动隐藏：mapVisible=true 时应排除
            "hidden": await self._make(
                session,
                "hidden",
                lat=31.1,
                lng=121.1,
                taken_at="2026-10-13T10:00:00",
                map_visible=False,
            ),
            # 空坐标：即使视口过滤关闭，mapOnly 也应排除
            "no_coords": await self._make(
                session, "no-coords", lat=None, lng=None, taken_at=None
            ),
        }

    async def _timeline(self, session, **kwargs):
        return await self._photos(session).timeline(
            include_all=True,
            type_=ResourceType.IMAGE,
            year=None,
            month=None,
            category_ids=None,
            tag_ids=None,
            include_untimed=True,
            **kwargs,
        )

    @staticmethod
    def _ids(timeline) -> set[int]:
        ids = {photo.id for day in timeline.days for photo in day.photos}
        ids.update(photo.id for photo in timeline.unknown_photos)
        return ids

    async def test_viewport_keeps_inside_and_boundary_only(self) -> None:
        async with self.factory() as session:
            ids = await self._seed(session)
            view = await self._timeline(
                session, map_visible=True, map_only=True, **VIEWPORT
            )
            self.assertEqual(
                self._ids(view),
                {ids["inside"], ids["boundary_low"], ids["boundary_high"]},
                "视口应包含边界点、排除室外/隐藏/空坐标资源",
            )
            self.assertEqual(view.total, 3)
            self.assertEqual(view.unknown_count, 0)

    async def test_viewport_excludes_outside_and_missing_coords_without_flags(self) -> None:
        async with self.factory() as session:
            ids = await self._seed(session)
            view = await self._timeline(session, **VIEWPORT)
            self.assertEqual(
                self._ids(view),
                {
                    ids["inside"],
                    ids["boundary_low"],
                    ids["boundary_high"],
                    ids["hidden"],
                },
                "未传 mapVisible 时只按坐标过滤；空坐标必须排除",
            )

    async def test_viewport_combines_with_map_visible_false(self) -> None:
        async with self.factory() as session:
            ids = await self._seed(session)
            hidden = await self._timeline(
                session, map_visible=False, map_only=True, **VIEWPORT
            )
            self.assertEqual(self._ids(hidden), {ids["hidden"]})

    async def test_partial_viewport_params_are_ignored(self) -> None:
        async with self.factory() as session:
            ids = await self._seed(session)
            partial = await self._timeline(
                session,
                map_visible=True,
                map_only=True,
                min_lat=30.0,
                max_lat=32.0,
            )
            self.assertEqual(
                self._ids(partial),
                {ids["inside"], ids["outside"], ids["boundary_low"], ids["boundary_high"]},
                "只有 minLat/maxLat 时不应启用视口过滤",
            )

    async def test_route_forwards_viewport_params_to_service(self) -> None:
        """API 路由必须把 minLat/maxLat/minLng/maxLng 透传给 application 层。"""
        async with self.factory() as session:
            ids = await self._seed(session)
            view = await photo_timeline(
                scope="image",
                type_=ResourceType.IMAGE,
                include_all=True,
                year=None,
                month=None,
                category_id=None,
                category_ids=None,
                image_category_ids=None,
                video_category_ids=None,
                image_exclude_category_ids=None,
                video_exclude_category_ids=None,
                tag_ids=None,
                date_from=None,
                date_to=None,
                include_untimed=True,
                map_visible=True,
                map_only=True,
                min_lat=30.0,
                max_lat=32.0,
                min_lng=120.0,
                max_lng=122.0,
                character_ids=None,
                person_ids=None,
                limit=None,
                cursor=None,
                service=self._photos(session),
            )
            self.assertEqual(
                self._ids(view),
                {ids["inside"], ids["boundary_low"], ids["boundary_high"]},
            )

    async def test_no_viewport_returns_all_old_contract(self) -> None:
        async with self.factory() as session:
            ids = await self._seed(session)
            all_rows = await self._timeline(session)
            self.assertEqual(self._ids(all_rows), set(ids.values()))
            self.assertEqual(all_rows.total, len(ids))

    async def test_viewport_applies_to_paginated_timeline(self) -> None:
        async with self.factory() as session:
            ids = await self._seed(session)
            expected = {ids["inside"], ids["boundary_low"], ids["boundary_high"]}
            photos = self._photos(session)
            kwargs = dict(
                include_all=True,
                type_=ResourceType.IMAGE,
                year=None,
                month=None,
                category_ids=None,
                tag_ids=None,
                include_untimed=True,
                map_visible=True,
                map_only=True,
                **VIEWPORT,
            )
            first = await photos.timeline(limit=2, **kwargs)
            self.assertEqual(first.total, 3)
            seen = self._ids(first)
            self.assertEqual(len(seen), 2)
            self.assertTrue(first.has_more)
            self.assertIsNotNone(first.next_cursor)
            second = await photos.timeline(limit=2, cursor=first.next_cursor, **kwargs)
            seen.update(self._ids(second))
            self.assertEqual(seen, expected, "分页后仍应只返回视口内资源")
            self.assertFalse(second.has_more)


class PhotoMapViewportApiContractTests(unittest.TestCase):
    def test_openapi_exposes_camel_case_viewport_aliases(self) -> None:
        client = TestClient(app)
        schema = client.get("/openapi.json").json()
        params = schema["paths"]["/library/photos/timeline"]["get"]["parameters"]
        by_name = {param["name"]: param for param in params}
        self.assertLessEqual({"minLat", "maxLat", "minLng", "maxLng"}, set(by_name))

        def number_schema(name: str) -> dict[str, object]:
            schema = dict(by_name[name]["schema"])
            any_of = schema.get("anyOf")
            if isinstance(any_of, list):
                for item in any_of:
                    if isinstance(item, dict) and item.get("type") == "number":
                        return item
            return schema

        lat_schema = number_schema("minLat")
        self.assertEqual(lat_schema["minimum"], -90)
        self.assertEqual(lat_schema["maximum"], 90)
        lng_schema = number_schema("maxLng")
        self.assertEqual(lng_schema["minimum"], -180)
        self.assertEqual(lng_schema["maximum"], 180)


if __name__ == "__main__":
    unittest.main()
