"""小说 OCR：把 PDF/图片逐页交给本机 tesseract，返回纯文本。"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

SUPPORTED_LANGUAGES = {'eng', 'chi_sim', 'chi_tra', 'jpn', 'kor'}
MAX_PAGES = 50


class OcrError(RuntimeError):
    pass


def tesseract_path() -> str | None:
    import shutil

    return shutil.which('tesseract')


def available_languages() -> list[str]:
    path = tesseract_path()
    if path is None:
        return []
    try:
        result = subprocess.run(
            [path, '--list-langs'], capture_output=True, text=True, timeout=5, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return []
    return [line.strip() for line in (result.stdout or '').splitlines()[1:] if line.strip()]


def _run_tesseract(image: Path, language: str, psm: int) -> str:
    path = tesseract_path()
    if path is None:
        raise OcrError('未检测到 Tesseract')
    try:
        result = subprocess.run(
            [path, str(image), 'stdout', '-l', language, '--psm', str(psm)],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise OcrError(f'Tesseract 运行失败：{exc}') from exc
    if result.returncode != 0:
        detail = (result.stderr or '').strip().splitlines()[-1:] or ['未知错误']
        raise OcrError(f'Tesseract 返回错误：{detail[0]}')
    return result.stdout.strip()


def run_text_ocr(
    path: Path, language: str, psm: int = 3, max_pages: int = MAX_PAGES
) -> dict[str, object]:
    if language not in SUPPORTED_LANGUAGES:
        raise OcrError(f'不支持的语言：{language}')
    if language not in available_languages():
        raise OcrError(f'Tesseract 未安装语言包：{language}')
    suffix = path.suffix.lower()
    if suffix == '.pdf':
        try:
            import pypdfium2 as pdfium
        except ImportError as exc:
            raise OcrError('PDF OCR 需要 pypdfium2') from exc
        pages: list[str] = []
        document = pdfium.PdfDocument(str(path))
        try:
            total = len(document)
            for index in range(min(total, max_pages)):
                page = document[index]
                try:
                    image = page.render(scale=144 / 72).to_pil()
                finally:
                    page.close()
                with tempfile.TemporaryDirectory() as tmp:
                    target = Path(tmp) / f'page-{index}.png'
                    image.save(target)
                    pages.append(_run_tesseract(target, language, psm))
        finally:
            document.close()
        return {
            'pages': pages,
            'total_pages': total,
            'truncated': total > max_pages,
            'text': '\n\n'.join(pages),
        }
    pages = [_run_tesseract(path, language, psm)]
    return {'pages': pages, 'total_pages': 1, 'truncated': False, 'text': pages[0]}
