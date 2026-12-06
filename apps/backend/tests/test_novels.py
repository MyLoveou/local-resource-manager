"""小说解析：TXT 正则分章、EPUB 目录/章节，以及阅读接口。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.novels import read_novel
from app.library.application.novels import parse_novel
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate


def _epub(path: Path) -> None:
    container = """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>"""
    opf = """<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="2.0">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:title>测试小说</dc:title><dc:creator>作者甲</dc:creator>
  </metadata>
  <manifest>
    <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>
    <item id="c1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
    <item id="c2" href="ch2.xhtml" media-type="application/xhtml+xml"/>
  </manifest>
  <spine toc="ncx"><itemref idref="c1"/><itemref idref="c2"/></spine>
</package>"""
    ncx = """<?xml version="1.0" encoding="utf-8"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
  <navMap>
    <navPoint id="n1"><navLabel><text>第一章 起点</text></navLabel><content src="ch1.xhtml"/></navPoint>
    <navPoint id="n2"><navLabel><text>第二章 终点</text></navLabel><content src="ch2.xhtml"/></navPoint>
  </navMap>
</ncx>"""
    ch1 = '<html><head><title>一章</title></head><body><h1>第一章 起点</h1><p>初始内容。</p></body></html>'
    ch2 = '<html><body><h1>第二章 终点</h1><p>后续内容。</p></body></html>'
    with zipfile.ZipFile(path, 'w') as zf:
        zf.writestr('META-INF/container.xml', container)
        zf.writestr('OEBPS/content.opf', opf)
        zf.writestr('OEBPS/toc.ncx', ncx)
        zf.writestr('OEBPS/ch1.xhtml', ch1)
        zf.writestr('OEBPS/ch2.xhtml', ch2)


class NovelParseTests(unittest.TestCase):
    def test_txt_splits_chinese_chapters(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / '斗破.txt'
            path.write_text(
                '第一章 陨落的天才\n内容一。\n第二章 斗气大陆\n内容二。\n第三章 客人\n内容三。',
                encoding='utf-8',
            )
            book = parse_novel(path)
            self.assertEqual(book.format, 'txt')
            self.assertEqual([c.title for c in book.chapters], ['第一章 陨落的天才', '第二章 斗气大陆', '第三章 客人'])
            self.assertIn('内容二', book.chapters[1].content)

    def test_txt_keeps_long_chapter_titles(self) -> None:
        heading = (
            '第一章 使用色色游戏对重度兄控的绝色妹妹，爆乳肥臀的妩媚妈妈，'
            '长腿毒舌的女神姐姐发布色情游戏直至完全攻略吧！（上）'
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / '长标题.txt'
            path.write_text(f'{heading}\n内容一。\n第二章 短标题\n内容二。', encoding='utf-8')
            book = parse_novel(path)
            self.assertEqual(book.chapters[0].title, heading)
            self.assertEqual(book.chapters[1].title, '第二章 短标题')

    def test_epub_reads_toc_and_spine(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'book.epub'
            _epub(path)
            book = parse_novel(path)
            self.assertEqual(book.title, '测试小说')
            self.assertEqual(book.author, '作者甲')
            self.assertEqual([c.title for c in book.chapters], ['第一章 起点', '第二章 终点'])
            self.assertIn('初始内容', book.chapters[0].content)

    def test_pdf_without_text_layer_reports_clear_error(self) -> None:
        from pypdf import PdfWriter

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'scan.pdf'
            writer = PdfWriter()
            writer.add_blank_page(width=100, height=100)
            with path.open('wb') as handle:
                writer.write(handle)
            with self.assertRaisesRegex(ValueError, '没有可提取的文字'):
                parse_novel(path)


class NovelApiTests(unittest.IsolatedAsyncioTestCase):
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

    async def _resource(self, type_: ResourceType, path: Path) -> int:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(Resource(type=type_, title='书', status=ResourceStatus.ACTIVE))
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

    async def test_api_returns_chapters(self) -> None:
        path = self.root / 'a.txt'
        path.write_text('第一章 开始\n正文\n第二章 继续\n正文二', encoding='utf-8')
        rid = await self._resource(ResourceType.NOVEL, path)
        async with self.factory() as session:
            book = await read_novel(rid, session)
        self.assertEqual(book.resource_id, rid)
        self.assertEqual(len(book.chapters), 2)
        self.assertEqual(book.chapters[1].title, '第二章 继续')

    async def test_api_rejects_non_novel(self) -> None:
        path = self.root / 'v.mp4'
        path.write_bytes(b'x')
        rid = await self._resource(ResourceType.VIDEO, path)
        async with self.factory() as session:
            with self.assertRaises(Exception) as caught:
                await read_novel(rid, session)
        self.assertEqual(getattr(caught.exception, 'status_code', None), 422)

    async def test_chapter_edit_persists_until_reset(self) -> None:
        from app.library.api.novels import NovelChapterUpdate, reset_chapter, save_chapter

        path = self.root / 'edit.txt'
        path.write_text('第一章 开始\n正文\n第二章 继续\n正文二', encoding='utf-8')
        rid = await self._resource(ResourceType.NOVEL, path)
        async with self.factory() as session:
            await save_chapter(rid, 1, NovelChapterUpdate(content='改写后的正文'), session)
            book = await read_novel(rid, session)
            self.assertEqual(book.chapters[1].content, '改写后的正文')
            self.assertEqual(book.chapters[1].title, '第二章 继续')
        async with self.factory() as session:
            await reset_chapter(rid, 1, session)
            book = await read_novel(rid, session)
            self.assertIn('正文二', book.chapters[1].content)

    def test_mobi_requires_calibre(self) -> None:
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'book.mobi'
            path.write_bytes(b'fake')
            with patch('app.library.application.novels.shutil.which', return_value=None):
                with self.assertRaises(ValueError) as caught:
                    parse_novel(path)
        self.assertIn('ebook-convert', str(caught.exception))
