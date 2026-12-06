"""小说 OCR 引擎探测：只探测本机 tesseract，不自动安装。"""

from __future__ import annotations

import asyncio
import shutil
import subprocess
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.ocr import (
    MAX_PAGES,
    SUPPORTED_LANGUAGES,
    OcrError,
    run_text_ocr,
)
from app.shared.db.db import get_session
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


class OcrRequest(StrictApiModel):
    resource_id: int = Field(ge=1)
    language: str = 'chi_sim'
    psm: int = Field(default=3, ge=1, le=13)
    max_pages: int = Field(default=MAX_PAGES, ge=1, le=MAX_PAGES)


class OcrPage(StrictApiModel):
    index: int
    text: str


class OcrResult(StrictApiModel):
    pages: list[OcrPage]
    total_pages: int
    truncated: bool
    text: str


@router.post('/library/novel/ocr')
async def ocr_novel(
    payload: OcrRequest, session: AsyncSession = Depends(get_session)
) -> OcrResult:
    if payload.language not in SUPPORTED_LANGUAGES:
        raise HTTPException(422, f'不支持的语言：{payload.language}')
    row = (
        await session.execute(
            text(
                'SELECT r.type, f.path FROM resources r '
                "JOIN files f ON f.resource_id = r.id AND f.role = 'primary' "
                "WHERE r.id = :rid AND r.status = 'active' LIMIT 1"
            ),
            {'rid': payload.resource_id},
        )
    ).first()
    if row is None:
        raise HTTPException(404, '小说不存在或没有主文件')
    if row.type != 'novel':
        raise HTTPException(422, '该资源不是小说')
    path = Path(row.path)
    if not path.is_file():
        raise HTTPException(404, '小说文件不存在')
    try:
        result = await asyncio.to_thread(
            run_text_ocr, path, payload.language, payload.psm, payload.max_pages
        )
    except OcrError as exc:
        raise HTTPException(422, str(exc)) from exc
    pages = result['pages']
    return OcrResult(
        pages=[OcrPage(index=index, text=text) for index, text in enumerate(pages)],
        total_pages=int(result['total_pages']),
        truncated=bool(result['truncated']),
        text=str(result['text']),
    )
