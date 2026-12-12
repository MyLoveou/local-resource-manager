"""小说解析：EPUB（zip + OPF/spine/NCX）与 TXT 正则分章，不引入第三方依赖。"""

from __future__ import annotations

import posixpath
import re
import shutil
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree


@dataclass
class NovelChapter:
    title: str
    content: str


@dataclass
class NovelBook:
    title: str
    author: str | None
    format: str
    chapters: list[NovelChapter] = field(default_factory=list)


class NeedsOcr(ValueError):
    """PDF 没有可提取文字层，需要 OCR；由上层决定是排队后台识别还是直接报错。

    继承 ValueError 是为了不破坏既有 `except ValueError` 调用方；带 path / total_pages
    便于上层建任务与展示进度。
    """

    def __init__(self, path: Path, total_pages: int = 0, sha256: str = '') -> None:
        super().__init__('PDF 中没有可提取的文字（需要 OCR）')
        self.path = path
        self.total_pages = total_pages
        self.sha256 = sha256


class _TextParser(HTMLParser):
    """抽取 XHTML 正文；段落/换行保留为换行，脚本与样式跳过。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0
        self._in_title = False
        self.title = ''

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {'script', 'style'}:
            self._skip += 1
        elif tag == 'title':
            self._in_title = True
        elif tag in {'p', 'div', 'br', 'li', 'tr', 'h1', 'h2', 'h3', 'h4', 'section'}:
            self.parts.append('\n')

    def handle_endtag(self, tag: str) -> None:
        if tag in {'script', 'style'} and self._skip:
            self._skip -= 1
        elif tag == 'title':
            self._in_title = False
        elif tag in {'p', 'div', 'li', 'tr', 'h1', 'h2', 'h3', 'h4', 'section'}:
            self.parts.append('\n')

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        if self._in_title:
            self.title += data
        else:
            self.parts.append(data)

    def text(self) -> str:
        raw = ''.join(self.parts)
        raw = raw.replace('\r\n', '\n').replace('\r', '\n')
        raw = re.sub(r'[ \t\u3000]+', ' ', raw)
        raw = re.sub(r' *\n *', '\n', raw)
        raw = re.sub(r'\n{3,}', '\n\n', raw)
        return raw.strip()


def _html_text(data: bytes) -> tuple[str, str]:
    parser = _TextParser()
    try:
        parser.feed(data.decode('utf-8', errors='replace'))
    except Exception:  # noqa: BLE001 - 坏章节不应中断整本书
        return '', ''
    return parser.text(), parser.title.strip()


def _local(tag: str) -> str:
    return tag.rsplit('}', 1)[-1]


def _epub_toc(zf: zipfile.ZipFile, opf_path: str) -> dict[str, str]:
    """把 NCX/nav 的 src 归一成 zip 内路径，映射到章节标题。"""
    base = posixpath.dirname(opf_path)
    try:
        opf = ElementTree.fromstring(zf.read(opf_path))
    except (KeyError, ElementTree.ParseError):
        return {}
    manifest: dict[str, tuple[str, str, str]] = {}
    spine: list[str] = []
    for node in opf.iter():
        name = _local(node.tag)
        if name == 'item':
            item_id = node.get('id') or ''
            href = node.get('href') or ''
            media = node.get('media-type') or ''
            props = node.get('properties') or ''
            manifest[item_id] = (href, media, props)
        elif name == 'itemref':
            ref = node.get('idref')
            if ref:
                spine.append(ref)

    toc: dict[str, str] = {}
    ncx_id = None
    nav_id = None
    for item_id, (href, media, props) in manifest.items():
        if media == 'application/x-dtbncx+xml':
            ncx_id = item_id
        if 'nav' in props.split():
            nav_id = item_id

    def add(href: str, title: str, from_path: str) -> None:
        clean = href.split('#', 1)[0]
        if not clean:
            return
        full = posixpath.normpath(posixpath.join(posixpath.dirname(from_path), clean))
        toc.setdefault(full, title.strip())
        toc.setdefault(posixpath.basename(full), title.strip())

    if ncx_id and ncx_id in manifest:
        ncx_href = manifest[ncx_id][0]
        ncx_path = posixpath.normpath(posixpath.join(base, ncx_href))
        try:
            root = ElementTree.fromstring(zf.read(ncx_path))
        except (KeyError, ElementTree.ParseError):
            root = None
        if root is not None:
            for nav in root.iter():
                if _local(nav.tag) != 'navPoint':
                    continue
                label = ''
                src = ''
                for child in nav:
                    if _local(child.tag) == 'navLabel':
                        for text in child.iter():
                            if _local(text.tag) == 'text' and text.text:
                                label = text.text.strip()
                                break
                    elif _local(child.tag) == 'content':
                        src = child.get('src') or ''
                if src:
                    add(src, label or '未命名章节', ncx_path)

    if nav_id and nav_id in manifest:
        nav_href = manifest[nav_id][0]
        nav_path = posixpath.normpath(posixpath.join(base, nav_href))

        class _NavParser(HTMLParser):
            def __init__(self) -> None:
                super().__init__(convert_charrefs=True)
                self.links: list[tuple[str, str]] = []
                self._href: str | None = None
                self._text: list[str] = []

            def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
                if tag == 'a':
                    self._href = dict(attrs).get('href')
                    self._text = []

            def handle_data(self, data: str) -> None:
                if self._href is not None:
                    self._text.append(data)

            def handle_endtag(self, tag: str) -> None:
                if tag == 'a' and self._href:
                    self.links.append((self._href, ''.join(self._text).strip()))
                    self._href = None

        parser = _NavParser()
        try:
            parser.feed(zf.read(nav_path).decode('utf-8', errors='replace'))
        except KeyError:
            parser.links = []
        for href, label in parser.links:
            add(href, label or '未命名章节', nav_path)

    if not toc:
        for item_id, (href, media, _props) in manifest.items():
            if 'html' in media or href.lower().endswith(('.xhtml', '.html', '.htm')):
                full = posixpath.normpath(posixpath.join(base, href))
                toc.setdefault(full, Path(full).stem)
    return toc


def _read_epub(path: Path) -> NovelBook:
    with zipfile.ZipFile(path) as zf:
        try:
            container = ElementTree.fromstring(zf.read('META-INF/container.xml'))
        except (KeyError, ElementTree.ParseError) as exc:
            raise ValueError('EPUB 缺少 container.xml') from exc
        opf_path = ''
        for node in container.iter():
            if _local(node.tag) == 'rootfile':
                opf_path = node.get('full-path') or ''
                break
        if not opf_path:
            raise ValueError('EPUB 缺少 OPF 路径')
        base = posixpath.dirname(opf_path)
        try:
            opf = ElementTree.fromstring(zf.read(opf_path))
        except (KeyError, ElementTree.ParseError) as exc:
            raise ValueError('EPUB 的 OPF 无法解析') from exc

        title = path.stem
        author: str | None = None
        manifest: dict[str, str] = {}
        spine: list[str] = []
        nav_ids: set[str] = set()
        for node in opf.iter():
            name = _local(node.tag)
            if name == 'title' and node.text and title == path.stem:
                title = node.text.strip() or title
            elif name == 'creator' and node.text and not author:
                author = node.text.strip() or None
            elif name == 'item':
                item_id = node.get('id') or ''
                href = node.get('href') or ''
                if item_id and href:
                    manifest[item_id] = href
                if 'nav' in (node.get('properties') or '').split():
                    nav_ids.add(item_id)
            elif name == 'itemref':
                ref = node.get('idref')
                if ref:
                    spine.append(ref)

        toc = _epub_toc(zf, opf_path)
        chapters: list[NovelChapter] = []
        for item_id in spine:
            if item_id in nav_ids:
                continue
            href = manifest.get(item_id)
            if not href:
                continue
            chapter_path = posixpath.normpath(posixpath.join(base, href))
            try:
                raw = zf.read(chapter_path)
            except KeyError:
                continue
            text, html_title = _html_text(raw)
            if not text:
                continue
            heading = toc.get(chapter_path) or toc.get(posixpath.basename(chapter_path))
            heading = heading or html_title or f'第 {len(chapters) + 1} 章'
            chapters.append(NovelChapter(title=heading, content=text))

    if not chapters:
        raise ValueError('EPUB 中没有可读章节')
    return NovelBook(title=title, author=author, format='epub', chapters=chapters)


_CHAPTER_RE = re.compile(
    r'(?m)^[ \t\u3000]*(?:第[0-9零〇一二三四五六七八九十百千万两]+[章节回卷部篇]'
    r'(?:[ \t\u3000:：、.．—-]*[^\n]{0,120})?'
    r'|Chapter[ \t]+[0-9]+(?:[ \t:：.-]*[^\n]{0,60})?'
    r'|CHAPTER[ \t]+[0-9]+(?:[ \t:：.-]*[^\n]{0,60})?)[ \t\u3000]*$'
)


def _decode_text(data: bytes) -> str:
    for encoding in ('utf-8-sig', 'utf-8', 'gb18030', 'big5', 'utf-16'):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode('utf-8', errors='replace')


def _read_txt(path: Path) -> NovelBook:
    text = _decode_text(path.read_bytes()).replace('\r\n', '\n').replace('\r', '\n')
    title = path.stem
    first_line = next((line.strip() for line in text.split('\n') if line.strip()), '')
    if first_line and len(first_line) <= 40 and not _CHAPTER_RE.match(first_line):
        title = first_line
    matches = list(_CHAPTER_RE.finditer(text))
    chapters: list[NovelChapter] = []
    if matches:
        preamble = text[: matches[0].start()].strip()
        if preamble:
            chapters.append(NovelChapter(title='前言', content=preamble))
        for index, match in enumerate(matches):
            end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            content = text[match.end() : end].strip()
            if not content:
                continue
            chapters.append(NovelChapter(title=match.group(0).strip(), content=content))
    if not chapters:
        chapters = [NovelChapter(title=title, content=text.strip())]
    if not chapters[0].content:
        raise ValueError('小说内容为空')
    return NovelBook(title=title, author=None, format='txt', chapters=chapters)


def _clean_pdf_text(raw: str) -> str:
    raw = raw.replace('\r\n', '\n').replace('\r', '\n')
    raw = re.sub(r'[ \t\u3000]+', ' ', raw)
    raw = re.sub(r' *\n *', '\n', raw)
    return re.sub(r'\n{3,}', '\n\n', raw).strip()


def _read_pdf(path: Path, *, allow_ocr: bool = True) -> NovelBook:
    """按页提取 PDF 文本。

    allow_ocr=False 且没有文字层时抛 NeedsOcr，把「慢识别」交给后台任务；
    仍为 True 的旧调用（parse_novel 默认、MOBI 解包出的 PDF）保持内联 OCR 行为。
    """
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - 依赖缺失时给出可读错误
        raise ValueError('PDF 解析依赖 pypdf 未安装') from exc
    try:
        reader = PdfReader(str(path))
    except Exception as exc:  # noqa: BLE001 - 损坏文件统一报可读错误
        raise ValueError('无法读取 PDF 文件') from exc
    chapters: list[NovelChapter] = []
    for number, page in enumerate(reader.pages, start=1):
        try:
            raw = page.extract_text() or ''
        except Exception:  # noqa: BLE001 - 单页失败不阻断整本
            raw = ''
        cleaned = _clean_pdf_text(raw)
        if cleaned:
            chapters.append(NovelChapter(title=f'第 {number} 页', content=cleaned))
    if not chapters and not allow_ocr:
        raise NeedsOcr(path, total_pages=len(reader.pages))
    if not chapters:
        from app.library.application.pdf_ocr import ocr_pdf_pages

        for number, raw in enumerate(ocr_pdf_pages(path), start=1):
            cleaned = _clean_pdf_text(raw)
            if cleaned:
                chapters.append(NovelChapter(title=f'第 {number} 页', content=cleaned))
    if not chapters:
        raise ValueError('PDF 中没有可提取的文字（OCR 也未识别出内容）')
    return NovelBook(title=path.stem, author=None, format='pdf', chapters=chapters)


def book_from_pages(path: Path, pages: list[str]) -> NovelBook:
    """把 OCR 结果（按页文本）装成和直接解析一致的 NovelBook。"""
    chapters: list[NovelChapter] = []
    for number, raw in enumerate(pages, start=1):
        cleaned = _clean_pdf_text(raw or '')
        if cleaned:
            chapters.append(NovelChapter(title=f'第 {number} 页', content=cleaned))
    if not chapters:
        raise ValueError('PDF 中没有可提取的文字（OCR 也未识别出内容）')
    return NovelBook(title=path.stem, author=None, format='pdf', chapters=chapters)


def _strip_html_tags(fragment: str) -> str:
    text, _ = _html_text(fragment.encode('utf-8', errors='replace'))
    return text.replace('\n', ' ').strip()


def _mobi_html_chapters(raw: bytes) -> list[NovelChapter]:
    """MOBI7 抽出的是单个 HTML，按一级/二级标题或分页标记切章。"""
    source = raw.decode('utf-8', errors='replace')
    parts = re.split(r'(?i)(?=<(?:mbp:)?pagebreak\b|<h[12][\s>])', source)
    chapters: list[NovelChapter] = []
    for part in parts:
        match = re.search(r'(?is)<h[12][^>]*>(.*?)</h[12]>', part)
        title = _strip_html_tags(match.group(1)) if match else ''
        body = re.sub(r'(?is)<h[12][^>]*>.*?</h[12]>', '', part, count=1)
        content, _ = _html_text(body.encode('utf-8', errors='replace'))
        if not content:
            continue
        chapters.append(NovelChapter(title=title or f'第 {len(chapters) + 1} 章', content=content))
    return chapters


def _read_mobi(path: Path) -> NovelBook:
    """MOBI/AZW3 交给 mobi 解包；KF8 产出 EPUB，MOBI7 产出 HTML。"""
    try:
        import mobi
    except ImportError as exc:  # pragma: no cover - 依赖缺失时给出可读错误
        raise ValueError('MOBI/AZW3 解析依赖 mobi 未安装') from exc
    tempdir = ''
    try:
        tempdir, extracted = mobi.extract(str(path))
        extracted_path = Path(extracted)
        suffix = extracted_path.suffix.lower()
        book: NovelBook
        if suffix == '.epub':
            book = _read_epub(extracted_path)
        elif suffix == '.html':
            raw = extracted_path.read_bytes()
            chapters = _mobi_html_chapters(raw)
            if not chapters:
                raise _EmptyMobiError('MOBI 中没有可读取的正文')
            _, title = _html_text(raw)
            book = NovelBook(
                title=title or path.stem,
                author=None,
                format='mobi',
                chapters=chapters,
            )
        elif suffix == '.pdf':
            book = _read_pdf(extracted_path)
        else:
            raise ValueError('无法识别 MOBI 解包结果')
        book.format = 'azw3' if path.suffix.lower() == '.azw3' else 'mobi'
        return book
    except ValueError:
        raise
    except Exception as exc:  # noqa: BLE001 - 第三方解析异常统一为可读错误
        raise ValueError('无法读取 MOBI/AZW3 文件') from exc
    finally:
        if tempdir:
            shutil.rmtree(tempdir, ignore_errors=True)



class _EmptyMobiError(ValueError):
    """Extraction succeeded but the MOBI contains no readable body text."""


def _read_ebook_convert(path: Path, source_format: str) -> NovelBook:
    """MOBI/AZW3 fallback: convert to EPUB with Calibre ebook-convert."""
    converter = shutil.which('ebook-convert') or shutil.which('ebook-convert.exe')
    if not converter:
        raise ValueError('MOBI/AZW3 requires Calibre e-book-convert on PATH')
    with tempfile.TemporaryDirectory(prefix='lrm-novel-') as tmp:
        target = Path(tmp) / f'{path.stem}.epub'
        try:
            result = subprocess.run(
                [converter, str(path), str(target)],
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError('MOBI/AZW3 conversion timed out after 120s') from exc
        if result.returncode != 0 or not target.is_file():
            detail = (result.stderr or result.stdout or '').strip().splitlines()
            hint = detail[-1] if detail else 'unknown error'
            raise ValueError(f'MOBI/AZW3 conversion failed: {hint[:200]}')
        book = _read_epub(target)
        book.format = source_format
        return book


def _read_mobi_or_convert(path: Path) -> NovelBook:
    try:
        return _read_mobi(path)
    except _EmptyMobiError:
        raise
    except Exception as exc:  # noqa: BLE001 - fall back to Calibre error message
        converter = shutil.which('ebook-convert') or shutil.which('ebook-convert.exe')
        if converter:
            return _read_ebook_convert(path, path.suffix.lower().lstrip('.'))
        raise ValueError('MOBI/AZW3 requires Calibre ebook-convert or the mobi package') from exc


def parse_novel(path: Path, *, allow_ocr: bool = True) -> NovelBook:
    suffix = path.suffix.lower()
    if suffix == '.epub':
        return _read_epub(path)
    if suffix == '.txt':
        return _read_txt(path)
    if suffix == '.pdf':
        return _read_pdf(path, allow_ocr=allow_ocr)
    if suffix in {'.mobi', '.azw3'}:
        return _read_mobi_or_convert(path)
    raise ValueError('unsupported novel format; use EPUB, MOBI, AZW3, TXT or PDF')
