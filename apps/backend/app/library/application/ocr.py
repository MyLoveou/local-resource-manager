"""小说 OCR：把 PDF/图片交给内置 RapidOCR，返回纯文本。

自动阅读（`pdf_ocr` → `ocr_jobs`）与手动「提取文本」都走这里，不再调用
外部 Tesseract 或子进程。``language`` / ``psm`` 参数保留给已有 API 与缓存键；
内置识别模型只承诺支持简体中文（chi_sim）与英文（eng），``psm`` 不再影响识别。
"""

from __future__ import annotations

import importlib.util
from importlib.metadata import PackageNotFoundError, version as package_version
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageOps

from app.ai.infrastructure.image_ocr import MODEL_ID, recognize_image

SUPPORTED_LANGUAGES = frozenset({'chi_sim', 'eng'})
MAX_PAGES = 50
PDF_RENDER_SCALE = 2.0

# (已处理页数, 总页数)；在后台工作线程里调用
PageProgress = Callable[[int, int], None]


class OcrError(RuntimeError):
    pass


def engine_available() -> bool:
    """内置 RapidOCR 是否可导入（随 requirements 安装，不需要系统另装引擎）。"""
    return importlib.util.find_spec('rapidocr') is not None


def engine_version() -> str | None:
    try:
        return f'RapidOCR {package_version("rapidocr")} · {MODEL_ID}'
    except PackageNotFoundError:
        return None


def available_languages() -> list[str]:
    return sorted(SUPPORTED_LANGUAGES) if engine_available() else []


def page_text(lines: list[dict[str, Any]]) -> str:
    """把 RapidOCR 的归一化文字框按「先上后下、先左后右」拼成可读文本。"""
    ordered = sorted(
        lines,
        key=lambda line: (
            min(point[1] for point in line['box']),
            min(point[0] for point in line['box']),
        ),
    )
    return '\n'.join(str(line['text']) for line in ordered).strip()


def _recognize(image: Image.Image) -> str:
    try:
        return page_text(recognize_image(image))
    except Exception as exc:  # noqa: BLE001 - 统一成 OcrError，调用方按页记录失败
        raise OcrError(f'RapidOCR 识别失败：{exc}') from exc


def run_text_ocr(
    path: Path,
    language: str = 'chi_sim',
    psm: int = 3,
    max_pages: int = MAX_PAGES,
    progress: PageProgress | None = None,
) -> dict[str, object]:
    """识别 PDF/图片；单页失败记入 failed_pages，整本都失败才抛 OcrError。"""
    if language not in SUPPORTED_LANGUAGES:
        raise OcrError(f'不支持的语言：{language}（内置 RapidOCR 支持 chi_sim / eng）')
    if not engine_available():
        raise OcrError('内置 RapidOCR 不可用，请检查后端依赖')
    suffix = path.suffix.lower()
    if suffix == '.pdf':
        try:
            import pypdfium2 as pdfium
        except ImportError as exc:
            raise OcrError('PDF OCR 需要 pypdfium2') from exc
        document = pdfium.PdfDocument(str(path))
        try:
            total = len(document)
            limit = min(total, max_pages)
            pages: list[str] = []
            failed: list[int] = []
            last_error: OcrError | None = None
            if progress is not None:
                progress(0, limit)
            for index in range(limit):
                page = document[index]
                text = ''
                try:
                    try:
                        bitmap = page.render(scale=PDF_RENDER_SCALE)
                        try:
                            image = bitmap.to_pil()
                        finally:
                            close_bitmap = getattr(bitmap, 'close', None)
                            if close_bitmap is not None:
                                close_bitmap()
                        text = _recognize(image)
                    except Exception as exc:  # noqa: BLE001 - 单页失败不阻断整本
                        failed.append(index)
                        last_error = (
                            exc
                            if isinstance(exc, OcrError)
                            else OcrError(f'PDF OCR 第 {index + 1} 页失败：{exc}')
                        )
                finally:
                    close_page = getattr(page, 'close', None)
                    if close_page is not None:
                        close_page()
                pages.append(text)
                if progress is not None:
                    progress(index + 1, limit)
            if failed and len(failed) == limit and last_error is not None:
                raise last_error
            return {
                'pages': pages,
                'total_pages': total,
                'truncated': total > max_pages,
                'text': '\n\n'.join(page for page in pages if page),
                'failed_pages': failed,
            }
        finally:
            document.close()
    if progress is not None:
        progress(0, 1)
    try:
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert('RGB')
            text = _recognize(image)
    except OcrError:
        raise
    except Exception as exc:  # noqa: BLE001 - 打不开图片也归为识别失败
        raise OcrError(f'无法读取图片：{exc}') from exc
    if progress is not None:
        progress(1, 1)
    return {
        'pages': [text],
        'total_pages': 1,
        'truncated': False,
        'text': text,
        'failed_pages': [],
    }
