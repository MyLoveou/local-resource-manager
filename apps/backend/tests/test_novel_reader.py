"""小说阅读器增强：清理规则、预览、进度与编辑审计。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.novel_progress import NovelProgressIn, get_progress, save_progress
from app.library.api.novel_rules import NovelRuleIn, create_rule, list_rules, preview_rules
from app.library.api.novels import (
    NovelChapterUpdate,
    get_novel,
    read_novel,
    reset_chapter,
    save_chapter,
)
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate


class NovelReaderTests(unittest.IsolatedAsyncioTestCase):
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

    async def _resource(self, body: str) -> int:
        path = self.root / 'book.txt'
        path.write_text(body, encoding='utf-8')
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=ResourceType.NOVEL, title='书', status=ResourceStatus.ACTIVE)
            )
            await repo.add_file(
                int(resource.id),
                path=str(path),
                sha256=None,
                size=path.stat().st_size,
                format_='txt',
                role='primary',
                commit=True,
            )
            await session.commit()
            return int(resource.id)

    async def test_builtin_rules_strip_download_site_lines(self) -> None:
        rid = await self._resource(
            '本书下载自搜书吧：www.soushu2023.com\n备用地址：https://x.example\n'
            '第一章 开始\n正文\n合作导航资源网站1：okb.daohangux.com'
        )
        async with self.factory() as session:
            rules = await list_rules(session)
            book = await get_novel(rid, session)
        self.assertGreaterEqual(len(rules), 5)
        all_text = '\n'.join(chapter.content for chapter in book.chapters)
        self.assertNotIn('本书下载自', all_text)
        self.assertNotIn('合作导航', all_text)
        self.assertIn('正文', all_text)

    async def test_custom_rule_preview_and_hits(self) -> None:
        rid = await self._resource('第一章 开始\n广告：下载APP\n正文一\n第二章 继续\n正文二')
        async with self.factory() as session:
            created = await create_rule(
                NovelRuleIn(name='去广告', pattern=r'^广告：.*$', replacement=''), session
            )
            preview = await preview_rules(rid, None, session)
            book = await read_novel(rid, session)
            hits = (
                await session.execute(
                    text('SELECT matches FROM novel_rule_hits WHERE resource_id=:rid AND rule_id=:rule'),
                    {'rid': rid, 'rule': created.id},
                )
            ).scalar_one()
        self.assertTrue(preview.chapters)
        self.assertNotIn('广告：', book.chapters[0].content)
        self.assertEqual(hits, 1)

    async def test_progress_round_trip(self) -> None:
        rid = await self._resource('第一章 开始\n正文')
        async with self.factory() as session:
            saved = await save_progress(
                rid,
                NovelProgressIn(mode='native', locator_type='epub', locator='epubcfi(/6/4)', percent=0.42),
                session,
            )
            loaded = await get_progress(rid, session)
        self.assertEqual(saved.percent, 0.42)
        self.assertEqual(loaded.locator, 'epubcfi(/6/4)')
        self.assertEqual(loaded.mode, 'native')

    async def test_edit_is_logged_and_reset(self) -> None:
        rid = await self._resource('第一章 开始\n正文\n第二章 继续\n正文二')
        async with self.factory() as session:
            await save_chapter(rid, 0, NovelChapterUpdate(content='改写'), session)
            await reset_chapter(rid, 0, session)
            logs = (
                await session.execute(
                    text(
                        'SELECT action FROM novel_edit_log WHERE resource_id=:rid ORDER BY id'
                    ),
                    {'rid': rid},
                )
            ).scalars().all()
            book = await read_novel(rid, session)
        self.assertEqual(logs, ['save', 'reset'])
        self.assertIn('正文', book.chapters[0].content)

    async def test_scanned_pdf_returns_quickly_with_ocr_state(self) -> None:
        """扫描版 PDF 首开不再同步跑 OCR：立即返回空章节 + 识别任务状态。"""
        from unittest.mock import patch

        from pypdf import PdfWriter

        path = self.root / 'book.pdf'
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        with path.open('wb') as handle:
            writer.write(handle)
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=ResourceType.NOVEL, title='扫描书', status=ResourceStatus.ACTIVE)
            )
            await repo.add_file(
                int(resource.id),
                path=str(path),
                sha256=None,
                size=path.stat().st_size,
                format_='pdf',
                role='primary',
                commit=True,
            )
            await session.commit()
            rid = int(resource.id)
        with patch('app.library.application.ocr_jobs._spawn', lambda task_id: None):
            async with self.factory() as session:
                book = await get_novel(rid, session)
        self.assertEqual(book.chapters, [])
        self.assertIsNotNone(book.ocr)
        self.assertIn(book.ocr.state, {'queued', 'running'})
        self.assertTrue(book.ocr.task_id)
        self.assertEqual(book.ocr.total, 0)


if __name__ == '__main__':
    unittest.main()
