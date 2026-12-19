"""统一 OCR 实现（内置 RapidOCR）的行为测试：不调用真实模型，注入识别结果。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from pypdf import PdfWriter

from app.library.application import ocr


def _lines(*texts: str) -> list[dict]:
    """构造 RapidOCR 形状的归一化文字框；输入顺序故意打乱（第一项在下面）。"""
    boxes = [
        [[0.1, 0.5], [0.9, 0.5], [0.9, 0.6], [0.1, 0.6]],
        [[0.1, 0.1], [0.9, 0.1], [0.9, 0.2], [0.1, 0.2]],
    ]
    return [
        {'text': texts[1], 'confidence': 0.9, 'box': boxes[0]},
        {'text': texts[0], 'confidence': 0.9, 'box': boxes[1]},
    ]


def _pdf(path: Path, pages: int) -> None:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=100, height=100)
    with path.open('wb') as handle:
        writer.write(handle)


class UnifiedOcrTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self._engine = patch.object(ocr, 'engine_available', return_value=True)
        self._engine.start()

    def tearDown(self) -> None:
        self._engine.stop()
        self._tmp.cleanup()

    def test_supported_languages_match_bundled_model(self) -> None:
        self.assertEqual(set(ocr.SUPPORTED_LANGUAGES), {'chi_sim', 'eng'})
        self.assertEqual(ocr.available_languages(), ['chi_sim', 'eng'])
        with patch.object(ocr, 'engine_available', return_value=False):
            self.assertEqual(ocr.available_languages(), [])

    def test_pdf_pages_use_bundled_rapidocr_and_sort_lines(self) -> None:
        path = self.root / 'scan.pdf'
        _pdf(path, 2)
        seen: list[int] = []

        def fake_recognize(_image):
            seen.append(1)
            return _lines('第一行', '第二行')

        progress: list[tuple[int, int]] = []
        with patch.object(ocr, 'recognize_image', side_effect=fake_recognize) as model:
            result = ocr.run_text_ocr(
                path, 'chi_sim', psm=7, max_pages=10, progress=lambda d, t: progress.append((d, t))
            )
        self.assertEqual(model.call_count, 2)
        self.assertEqual(len(seen), 2)
        self.assertEqual(result['pages'], ['第一行\n第二行', '第一行\n第二行'])
        self.assertEqual(result['total_pages'], 2)
        self.assertFalse(result['truncated'])
        self.assertEqual(result['failed_pages'], [])
        self.assertEqual(result['text'], '第一行\n第二行\n\n第一行\n第二行')
        self.assertEqual(progress, [(0, 2), (1, 2), (2, 2)])

    def test_truncates_to_max_pages(self) -> None:
        path = self.root / 'scan.pdf'
        _pdf(path, 3)
        with patch.object(ocr, 'recognize_image', return_value=_lines('甲', '乙')) as model:
            result = ocr.run_text_ocr(path, 'eng', max_pages=2)
        self.assertEqual(model.call_count, 2)
        self.assertEqual(result['total_pages'], 3)
        self.assertTrue(result['truncated'])
        self.assertEqual(len(result['pages']), 2)

    def test_image_uses_rapidocr_not_external_process(self) -> None:
        path = self.root / 'page.png'
        Image.new('RGB', (16, 16), 'white').save(path)
        with (
            patch.object(ocr, 'recognize_image', return_value=_lines('站', '出口')) as model,
            patch('subprocess.run', side_effect=AssertionError('不应再调用子进程')),
        ):
            result = ocr.run_text_ocr(path, 'eng', psm=3)
        model.assert_called_once()
        self.assertEqual(result['pages'], ['站\n出口'])
        self.assertEqual(result['text'], '站\n出口')
        self.assertEqual(result['total_pages'], 1)
        self.assertEqual(result['failed_pages'], [])

    def test_partial_page_failure_is_recorded(self) -> None:
        path = self.root / 'scan.pdf'
        _pdf(path, 2)
        with patch.object(
            ocr, 'recognize_image', side_effect=[RuntimeError('boom'), _lines('成功', '页')]
        ):
            result = ocr.run_text_ocr(path, 'chi_sim')
        self.assertEqual(result['pages'], ['', '成功\n页'])
        self.assertEqual(result['failed_pages'], [0])
        self.assertEqual(result['text'], '成功\n页')

    def test_all_pages_failing_raises_ocr_error(self) -> None:
        path = self.root / 'scan.pdf'
        _pdf(path, 2)
        with patch.object(ocr, 'recognize_image', side_effect=RuntimeError('模型坏了')):
            with self.assertRaises(ocr.OcrError) as caught:
                ocr.run_text_ocr(path, 'chi_sim')
        self.assertIn('模型坏了', str(caught.exception))

    def test_unreadable_image_raises_ocr_error(self) -> None:
        path = self.root / 'broken.png'
        path.write_bytes(b'not an image')
        with patch.object(ocr, 'recognize_image') as model:
            with self.assertRaises(ocr.OcrError):
                ocr.run_text_ocr(path, 'chi_sim')
        model.assert_not_called()

    def test_unsupported_language_raises_before_running_engine(self) -> None:
        path = self.root / 'page.png'
        Image.new('RGB', (8, 8), 'white').save(path)
        with patch.object(ocr, 'recognize_image') as model:
            with self.assertRaises(ocr.OcrError) as caught:
                ocr.run_text_ocr(path, 'jpn')
        self.assertIn('不支持的语言', str(caught.exception))
        model.assert_not_called()

    def test_missing_builtin_engine_raises_ocr_error(self) -> None:
        path = self.root / 'page.png'
        Image.new('RGB', (8, 8), 'white').save(path)
        with (
            patch.object(ocr, 'engine_available', return_value=False),
            patch.object(ocr, 'recognize_image') as model,
        ):
            with self.assertRaises(ocr.OcrError) as caught:
                ocr.run_text_ocr(path, 'chi_sim')
        self.assertIn('RapidOCR', str(caught.exception))
        model.assert_not_called()


if __name__ == '__main__':
    unittest.main()
