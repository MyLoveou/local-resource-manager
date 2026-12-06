"""Render scanned PDF pages and OCR them with the local image model."""

from __future__ import annotations

from pathlib import Path

from app.ai.infrastructure.image_ocr import recognize_image
from app.shared.log import logger

MAX_PAGES = 200
RENDER_SCALE = 2.0


def ocr_pdf_pages(path: Path, max_pages: int = MAX_PAGES) -> list[str]:
    """Return OCR text per page; empty list when rendering/OCR is unavailable."""
    try:
        import pypdfium2 as pdfium
    except ImportError:
        logger.warning('OCR 需要 pypdfium2')
        return []
    document = None
    try:
        document = pdfium.PdfDocument(str(path))
        pages: list[str] = []
        for index in range(min(len(document), max_pages)):
            page = document[index]
            bitmap = None
            try:
                bitmap = page.render(scale=RENDER_SCALE)
                lines = recognize_image(bitmap.to_pil())
            finally:
                close = getattr(bitmap, 'close', None)
                if close is not None:
                    close()
                close = getattr(page, 'close', None)
                if close is not None:
                    close()
            ordered = sorted(
                lines,
                key=lambda line: (
                    min(point[1] for point in line['box']),
                    min(point[0] for point in line['box']),
                ),
            )
            text = '\n'.join(line['text'] for line in ordered).strip()
            pages.append(text)
        return pages
    except (OSError, ValueError, MemoryError) as exc:
        logger.warning('PDF OCR 失败 %s: %s', path, exc)
        return []
    finally:
        if document is not None:
            document.close()
