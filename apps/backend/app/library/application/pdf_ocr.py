"""Render scanned PDF pages and OCR them with the local image model.

首次渲染/识别很慢（扫描版常见 100+ 页），所以这里只负责「逐页识别 + 逐页报进度 +
单页失败不阻断整本」；调度、进度落库与缓存由 `ocr_jobs` 负责，不要在请求线程直接调用。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from app.ai.infrastructure.image_ocr import recognize_image
from app.shared.log import logger

MAX_PAGES = 200
RENDER_SCALE = 2.0

# (已处理页数, 总页数)；在后台工作线程里调用
PageProgress = Callable[[int, int], None]


class PdfOcrUnavailable(RuntimeError):
    """OCR 依赖（pypdfium2 / 本地识别模型）不可用或整本识别失败。"""


@dataclass
class PdfOcrResult:
    pages: list[str]
    total_pages: int
    truncated: bool
    failed_pages: list[int] = field(default_factory=list)


def _page_text(lines: list[dict]) -> str:
    ordered = sorted(
        lines,
        key=lambda line: (
            min(point[1] for point in line['box']),
            min(point[0] for point in line['box']),
        ),
    )
    return '\n'.join(line['text'] for line in ordered).strip()


def ocr_pdf_detailed(
    path: Path, max_pages: int = MAX_PAGES, progress: PageProgress | None = None
) -> PdfOcrResult:
    """逐页 OCR；单页失败记入 failed_pages 继续，整本都失败才抛错。"""
    try:
        import pypdfium2 as pdfium
    except ImportError as exc:
        raise PdfOcrUnavailable('PDF OCR 需要 pypdfium2') from exc
    document = None
    try:
        document = pdfium.PdfDocument(str(path))
        total = len(document)
        limit = min(total, max_pages)
        pages: list[str] = []
        failed: list[int] = []
        last_error = ''
        if progress is not None:
            progress(0, limit)
        for index in range(limit):
            page = document[index]
            text = ''
            try:
                bitmap = page.render(scale=RENDER_SCALE)
                try:
                    text = _page_text(recognize_image(bitmap.to_pil()))
                finally:
                    close = getattr(bitmap, 'close', None)
                    if close is not None:
                        close()
            except Exception as exc:  # noqa: BLE001 - 单页失败不阻断整本
                failed.append(index)
                last_error = str(exc)
                logger.warning('PDF OCR 第 %s 页失败 %s: %s', index + 1, path, exc)
            finally:
                close = getattr(page, 'close', None)
                if close is not None:
                    close()
            pages.append(text)
            if progress is not None:
                progress(index + 1, limit)
        if failed and len(failed) == limit:
            raise PdfOcrUnavailable(f'PDF OCR 全部页失败：{last_error or "未知错误"}')
        return PdfOcrResult(
            pages=pages,
            total_pages=total,
            truncated=total > max_pages,
            failed_pages=failed,
        )
    except (OSError, ValueError, MemoryError) as exc:
        raise PdfOcrUnavailable(f'PDF OCR 失败：{exc}') from exc
    finally:
        if document is not None:
            document.close()


def ocr_pdf_pages(path: Path, max_pages: int = MAX_PAGES) -> list[str]:
    """同步逐页识别（兼容旧调用方）；依赖缺失或整体失败时返回空列表。"""
    try:
        return ocr_pdf_detailed(path, max_pages).pages
    except PdfOcrUnavailable as exc:
        logger.warning('PDF OCR 不可用 %s: %s', path, exc)
        return []
