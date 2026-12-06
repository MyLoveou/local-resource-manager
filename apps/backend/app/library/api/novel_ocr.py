"""小说 OCR 引擎探测：只探测本机 tesseract，不自动安装。"""

from __future__ import annotations

import shutil
import subprocess

from fastapi import APIRouter

from app.shared.models import StrictApiModel

router = APIRouter(tags=['library'])

DOWNLOAD_URL = 'https://github.com/UB-Mannheim/tesseract/wiki'


class OcrEngine(StrictApiModel):
    installed: bool
    version: str | None = None
    path: str | None = None
    languages: list[str] = []
    download_url: str = DOWNLOAD_URL


@router.get('/library/novel/ocr/engine')
async def get_ocr_engine() -> OcrEngine:
    path = shutil.which('tesseract')
    if path is None:
        return OcrEngine(installed=False)
    version: str | None = None
    try:
        result = subprocess.run(
            [path, '--version'], capture_output=True, text=True, timeout=5, check=False
        )
        first = (result.stdout or result.stderr or '').splitlines()
        if first:
            version = first[0].strip()
    except (OSError, subprocess.SubprocessError):
        version = None
    languages: list[str] = []
    try:
        result = subprocess.run(
            [path, '--list-langs'], capture_output=True, text=True, timeout=5, check=False
        )
        lines = (result.stdout or '').splitlines()
        languages = [line.strip() for line in lines[1:] if line.strip()]
    except (OSError, subprocess.SubprocessError):
        languages = []
    return OcrEngine(installed=True, version=version, path=path, languages=languages)
