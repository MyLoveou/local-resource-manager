"""Scanned PDFs fall back to the local OCR pipeline."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfWriter

from app.library.application.ocr import OcrError
from app.library.application.pdf_ocr import (
    PdfOcrUnavailable,
    ocr_pdf_detailed,
    ocr_pdf_pages,
)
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


class PdfOcrAdapterTests(unittest.TestCase):
    def test_detailed_delegates_to_unified_rapidocr_text_ocr(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'scan.pdf'
            path.write_bytes(b'%PDF-1.4 fake')
            with patch(
                'app.library.application.pdf_ocr.run_text_ocr',
                return_value={
                    'pages': ['第一页', ''],
                    'total_pages': 2,
                    'truncated': True,
                    'text': '第一页',
                    'failed_pages': [1],
                },
            ) as unified:
                result = ocr_pdf_detailed(path, max_pages=3)
        unified.assert_called_once_with(path, 'chi_sim', 0, 3, None)
        self.assertEqual(result.pages, ['第一页', ''])
        self.assertEqual(result.total_pages, 2)
        self.assertTrue(result.truncated)
        self.assertEqual(result.failed_pages, [1])

    def test_detailed_maps_ocr_error_to_unavailable(self) -> None:
        with patch(
            'app.library.application.pdf_ocr.run_text_ocr',
            side_effect=OcrError('内置模型不可用'),
        ):
            with self.assertRaises(PdfOcrUnavailable) as caught:
                ocr_pdf_detailed(Path('x.pdf'))
        self.assertIn('内置模型不可用', str(caught.exception))

    def test_pages_returns_empty_list_when_unavailable(self) -> None:
        with patch(
            'app.library.application.pdf_ocr.run_text_ocr',
            side_effect=OcrError('boom'),
        ):
            self.assertEqual(ocr_pdf_pages(Path('x.pdf')), [])
