"""Scanned PDFs fall back to the local OCR pipeline."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfWriter

from app.library.application.novels import parse_novel


class PdfOcrTests(unittest.TestCase):
    def test_scanned_pdf_uses_ocr_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'scan.pdf'
            writer = PdfWriter()
            writer.add_blank_page(width=100, height=100)
            with path.open('wb') as handle:
                writer.write(handle)
            with patch(
                'app.library.application.pdf_ocr.ocr_pdf_pages',
                return_value=['识别出的第一页'],
            ):
                book = parse_novel(path)
        self.assertEqual(book.format, 'pdf')
        self.assertEqual([chapter.content for chapter in book.chapters], ['识别出的第一页'])
        self.assertEqual(book.chapters[0].title, '第 1 页')
