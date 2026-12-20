"""AV 番号解析、元数据合并与 API。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.resources import parse_av_metadata, parse_av_metadata_batch
from app.library.application.schemas import AvMetadataBatchRequest
from app.library.domain.av_metadata import (
    apply_av_metadata,
    extract_code,
    merge_catalog,
    parse_av_name,
)
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.scrape.application.providers import providers_for
from app.scrape.application.providers.avcode import AvCodeProvider
from app.shared.db.migrations import migrate


class AvMetadataTests(unittest.TestCase):
    def test_standard_code_with_date_and_studio(self) -> None:
        meta = parse_av_name('SSIS-001 2024-01-02 新人ベスト')
        self.assertEqual(meta.code, 'SSIS-001')
        self.assertEqual(meta.release_date, '2024-01-02')
        self.assertEqual(meta.studio, 'S1')
        self.assertIn('新人', meta.title)
        self.assertNotIn('SSIS', meta.title)

    def test_fc2_and_heyzo(self) -> None:
        self.assertEqual(extract_code('FC2-PPV-1234567 sample'), 'FC2-PPV-1234567')
        self.assertEqual(extract_code('HEYZO-1234 sample'), 'HEYZO-1234')
        self.assertEqual(extract_code('123456-789 sample'), '123456-789')

    def test_codec_names_are_not_codes(self) -> None:
        self.assertIsNone(extract_code('movie H265 1080p x264'))
        self.assertIsNone(extract_code('AAC-2 audio only'))

    def test_apply_without_code_keeps_title(self) -> None:
        title, catalog = apply_av_metadata('普通标题', '普通文件')
        self.assertEqual(title, '普通标题')
        self.assertIsNone(catalog)

    def test_merge_keeps_existing_fields(self) -> None:
        catalog = merge_catalog(None, parse_av_name('SSIS-001 2024-01-02'))
        self.assertEqual(catalog.platform, 'S1')
        self.assertEqual(catalog.source, 'local-av')
        self.assertEqual(catalog.source_id, 'SSIS-001')
        self.assertTrue(any(item['key'] == '番号' for item in catalog.infobox))


class AvCodeProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_search_and_detail(self) -> None:
        provider = AvCodeProvider()
        hits = await provider.search('SSIS-001 2024-01-02 新人')
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].source, 'avcode')
        detail = await provider.detail(hits[0].key)
        self.assertEqual(detail.catalog.source_id, 'SSIS-001')
        self.assertEqual(detail.catalog.platform, 'S1')

    async def test_search_without_code_is_empty(self) -> None:
        provider = AvCodeProvider()
        self.assertEqual(await provider.search('普通文件'), [])

    def test_av_route_uses_local_provider(self) -> None:
        self.assertTrue(any(isinstance(provider, AvCodeProvider) for provider in providers_for(ResourceType.AV)))


class AvMetadataApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        db = self.root / 't.db'
        conn = sqlite3.connect(db)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f'sqlite+aiosqlite:///{db.as_posix()}')
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _resource(self, type_: ResourceType, source: str) -> int:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(
                    type=type_,
                    title='未识别标题',
                    source_name=source,
                    status=ResourceStatus.ACTIVE,
                )
            )
            return int(resource.id)

    async def test_parse_fills_catalog_and_title(self) -> None:
        rid = await self._resource(ResourceType.AV, 'SSIS-001 2024-01-02 新人')
        async with self.factory() as session:
            repo = ResourceRepository(session)
            updated = await parse_av_metadata(rid, (repo, None))  # type: ignore[arg-type]
        self.assertEqual(updated.title, '新人')
        self.assertEqual(updated.catalog.platform, 'S1')
        self.assertEqual(updated.catalog.source_id, 'SSIS-001')

    async def test_parse_rejects_non_av(self) -> None:
        rid = await self._resource(ResourceType.MOVIE, 'SSIS-001')
        async with self.factory() as session:
            with self.assertRaises(HTTPException) as ctx:
                await parse_av_metadata(rid, (ResourceRepository(session), None))  # type: ignore[arg-type]
        self.assertEqual(ctx.exception.status_code, 422)

    async def test_parse_rejects_without_code(self) -> None:
        rid = await self._resource(ResourceType.AV, '普通文件')
        async with self.factory() as session:
            with self.assertRaises(HTTPException) as ctx:
                await parse_av_metadata(rid, (ResourceRepository(session), None))  # type: ignore[arg-type]
        self.assertEqual(ctx.exception.status_code, 422)

    async def test_batch_recognizes_av_and_reports_each_failure(self) -> None:
        ok1 = await self._resource(ResourceType.AV, 'SSIS-001 2024-01-02 新人')
        ok2 = await self._resource(ResourceType.AV, 'FC2-PPV-1234567 sample title')
        non_av = await self._resource(ResourceType.MOVIE, 'SSIS-002')
        no_code = await self._resource(ResourceType.AV, '普通文件')
        missing = 987654
        async with self.factory() as session:
            repo = ResourceRepository(session)
            result = await parse_av_metadata_batch(
                AvMetadataBatchRequest(ids=[ok1, non_av, ok2, no_code, missing, ok1]),
                (repo, None),  # type: ignore[arg-type]
            )
            self.assertEqual(result.ok, [ok1, ok2])  # 重复 id 只处理一次
            reasons = {item.id: item.message for item in result.failed}
            self.assertEqual(len(result.failed), 3)
            self.assertEqual(reasons[non_av], '该资源不是 AV')
            self.assertEqual(reasons[no_code], '未从标题中识别出番号')
            self.assertEqual(reasons[missing], '资源不存在')
            first = await repo.get(ok1)
            self.assertEqual(first.title, '新人')
            self.assertEqual(first.catalog.platform, 'S1')
            self.assertEqual(first.catalog.source_id, 'SSIS-001')
            second = await repo.get(ok2)
            self.assertEqual(second.catalog.source_id, 'FC2-PPV-1234567')
            self.assertEqual(second.catalog.platform, 'FC2')
            untouched = await repo.get(non_av)
            self.assertEqual(untouched.title, '未识别标题')
            self.assertIsNone(untouched.catalog)

    async def test_single_parse_still_works_after_batch(self) -> None:
        rid = await self._resource(ResourceType.AV, 'SSIS-001 2024-01-02 新人')
        async with self.factory() as session:
            repo = ResourceRepository(session)
            batch = await parse_av_metadata_batch(
                AvMetadataBatchRequest(ids=[rid]), (repo, None)  # type: ignore[arg-type]
            )
            self.assertEqual(batch.ok, [rid])
            updated = await parse_av_metadata(rid, (repo, None))  # type: ignore[arg-type]
            self.assertEqual(updated.catalog.source_id, 'SSIS-001')
            self.assertTrue(any(item['key'] == '番号' for item in (updated.catalog.infobox or [])))

    def test_batch_request_limits_ids(self) -> None:
        with self.assertRaises(ValidationError):
            AvMetadataBatchRequest(ids=[])
        with self.assertRaises(ValidationError):
            AvMetadataBatchRequest(ids=list(range(201)))


class AvMetadataBatchHttpTests(unittest.TestCase):
    def setUp(self) -> None:
        from fastapi.testclient import TestClient
        from sqlalchemy.pool import NullPool

        from app.main import app
        from app.shared.config import settings
        from app.shared.db.db import get_session

        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Path(self._tmp.name).resolve() / 'av_http.db'
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self._prev_token = settings.token
        settings.token = ''
        self.engine = create_async_engine(
            f'sqlite+aiosqlite:///{self.db.as_posix()}', poolclass=NullPool
        )
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

        async def _session_override():
            async with self.factory() as session:
                yield session

        self.app = app
        self.get_session = get_session
        app.dependency_overrides[get_session] = _session_override
        self.client = TestClient(app)

    def tearDown(self) -> None:
        import asyncio

        from app.shared.config import settings

        self.client.close()
        asyncio.run(self.engine.dispose())
        self.app.dependency_overrides.pop(self.get_session, None)
        settings.token = self._prev_token
        self._tmp.cleanup()

    def _insert(self, type_: str, title: str, source: str) -> int:
        conn = sqlite3.connect(self.db)
        try:
            with conn:
                cursor = conn.execute(
                    'INSERT INTO resources (type, title, source_name, status) '
                    "VALUES (?, ?, ?, 'active')",
                    (type_, title, source),
                )
                return int(cursor.lastrowid)
        finally:
            conn.close()

    def test_batch_route_returns_ok_and_failed_details(self) -> None:
        av = self._insert('av', '未识别标题', 'SSIS-001 2024-01-02 新人')
        image = self._insert('image', '普通图片', '普通图片')
        response = self.client.post(
            '/library/resources/av-metadata/batch', json={'ids': [av, image]}
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()['data']
        self.assertEqual(body['ok'], [av])
        self.assertEqual(body['failed'], [{'id': image, 'message': '该资源不是 AV'}])
        detail = self.client.get(f'/library/resources/{av}')
        self.assertEqual(detail.status_code, 200, detail.text)
        row = detail.json()['data']
        self.assertEqual(row['title'], '新人')
        self.assertEqual(row['catalog']['sourceId'], 'SSIS-001')
        self.assertEqual(row['catalog']['platform'], 'S1')

    def test_batch_route_rejects_empty_ids(self) -> None:
        response = self.client.post('/library/resources/av-metadata/batch', json={'ids': []})
        self.assertEqual(response.status_code, 422, response.text)

    def test_single_route_still_returns_422_without_code(self) -> None:
        av = self._insert('av', '普通文件', '普通文件')
        response = self.client.post(f'/library/resources/{av}/av-metadata')
        self.assertEqual(response.status_code, 422, response.text)
