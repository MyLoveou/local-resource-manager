"""Scanned PDF pages → 内置 RapidOCR 逐页文本（`ocr.run_text_ocr` 的兼容适配层）。

首次渲染/识别很慢（扫描版常见 100+ 页），所以这里只负责「逐页识别 + 逐页报进度 +
单页失败不阻断整本」；调度、进度落库与缓存由 `ocr_jobs` 负责，不要在请求线程直接调用。
自动阅读与手动「提取文本」共用 `ocr.run_text_ocr`，不再有第二套 Tesseract 栈。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from app.library.application.ocr import PDF_RENDER_SCALE, OcrError, run_text_ocr
from app.shared.log import logger

MAX_PAGES = 200
RENDER_SCALE = PDF_RENDER_SCALE

# (已处理页数, 总页数)；在后台工作线程里调用
PageProgress = Callable[[int, int], None]


class PdfOcrUnavailable(RuntimeError):
    """OCR 依赖（pypdfium2 / 内置识别模型）不可用或整本识别失败。"""


@dataclass
class PdfOcrResult:
    pages: list[str]
    total_pages: int
    truncated: bool
    failed_pages: list[int] = field(default_factory=list)


def ocr_pdf_detailed(
    path: Path, max_pages: int = MAX_PAGES, progress: PageProgress | None = None
) -> PdfOcrResult:
    """逐页 OCR；单页失败记入 failed_pages 继续，整本都失败才抛错。"""
    try:
        result = run_text_ocr(path, 'chi_sim', 0, max_pages, progress)
    except OcrError as exc:
        raise PdfOcrUnavailable(str(exc)) from exc
    except (OSError, ValueError, MemoryError) as exc:
        raise PdfOcrUnavailable(f'PDF OCR 失败：{exc}') from exc
    return PdfOcrResult(
        pages=[str(page) for page in result['pages']],  # type: ignore[index]
        total_pages=int(result['total_pages']),  # type: ignore[arg-type]
        truncated=bool(result['truncated']),
        failed_pages=[int(index) for index in (result.get('failed_pages') or [])],  # type: ignore[union-attr]
    )


def ocr_pdf_pages(path: Path, max_pages: int = MAX_PAGES) -> list[str]:
    """同步逐页识别（兼容旧调用方）；依赖缺失或整体失败时返回空列表。"""
    try:
        return ocr_pdf_detailed(path, max_pages).pages
    except PdfOcrUnavailable as exc:
        logger.warning('PDF OCR 不可用 %s: %s', path, exc)
        return []
