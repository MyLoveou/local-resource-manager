"""PDF page annotations are stored beside the file, never inside the PDF."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfWriter
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.novel_annotations import (
    PdfAnnotationIn,
    create_pdf_annotation,
    delete_pdf_annotation,
    list_pdf_annotations,
)
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate


class PdfAnnotationTests(unittest.IsolatedAsyncioTestCase):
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

    async def _resource(self, type_: ResourceType, suffix: str = '.pdf') -> int:
        path = self.root / f'book{suffix}'
        if suffix == '.pdf':
            writer = PdfWriter()
            writer.add_blank_page(width=100, height=100)
            with path.open('wb') as handle:
                writer.write(handle)
        else:
            path.write_bytes(b'x')
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=type_, title='book', status=ResourceStatus.ACTIVE)
            )
            await repo.add_file(
                int(resource.id),
                path=str(path),
                sha256=None,
                size=path.stat().st_size,
                format_=path.suffix.lstrip('.'),
                role='primary',
                commit=True,
            )
            await session.commit()
            return int(resource.id)

    async def test_annotation_roundtrip_and_delete(self) -> None:
        rid = await self._resource(ResourceType.NOVEL)
        async with self.factory() as session:
            created = await create_pdf_annotation(
                rid, PdfAnnotationIn(page=3, note=' 重点 '), session
            )
            self.assertEqual((created.page, created.note), (3, '重点'))
            listed = await list_pdf_annotations(rid, session)
            self.assertEqual([(item.page, item.note) for item in listed], [(3, '重点')])
            await delete_pdf_annotation(rid, created.id, session)
            self.assertEqual(await list_pdf_annotations(rid, session), [])

    async def test_rejects_non_pdf_and_non_novel(self) -> None:
        rid = await self._resource(ResourceType.NOVEL, '.txt')
        async with self.factory() as session:
            with self.assertRaises(Exception) as caught:
                await list_pdf_annotations(rid, session)
        self.assertEqual(getattr(caught.exception, 'status_code', None), 422)

        rid = await self._resource(ResourceType.VIDEO)
        async with self.factory() as session:
            with self.assertRaises(Exception) as caught:
                await list_pdf_annotations(rid, session)
        self.assertEqual(getattr(caught.exception, 'status_code', None), 422)
